"""Run exactly the registered two-item E0 config and score with NVIDIA/RULER."""
import csv
import gzip
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

from preflight import ROOT, NATIVE, verify, register, sha

sys.path[:0] = [str(ROOT/"src"),str(NATIVE)]


def evaluate(c, rows):
    import yaml
    from RULER.evaluation.export_predictions import build_eval_row
    from RULER.pred_pipeline.io import make_record_uid
    out = Path(c["output"])
    task = c["task"]
    folder = Path(c["evaluation_root"])
    folder.mkdir()
    roster = {}
    with (folder/f"{task}.jsonl").open("w") as f:
        for record in map(json.loads,(out/"items.jsonl").read_text().splitlines()):
            i, arm = record["pos"], record["arm"]
            row=rows[i]
            identity=f"{task}-{i}-{arm}"
            result=dict(index=row["index"],source_row_position=i,answers=row["outputs"],status="ok",
                        record_uid=make_record_uid(task,131072,i,row["index"]),pred=record["pred"],case_name=identity)
            export=build_eval_row(task=task,context_length=131072,source_row=row,result_row=result,
                                  row_position=i,prediction_file_name="items.jsonl")
            f.write(json.dumps(export)+"\n")
            roster[identity]=(i,arm)
    env=dict(os.environ,PYTHONPATH=str(NATIVE/"RULER/evaluation/compat"))
    with (folder/"stdout.log").open("w") as f:
        subprocess.run([sys.executable,c["evaluator"],"--data_dir",str(folder),"--benchmark","synthetic"],
                       env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    task_type=yaml.safe_load((Path(c["evaluator"]).parents[1]/"synthetic.yaml").read_text())[task]["task"]
    metric=runpy.run_path(c["metric"])["TASKS"][task_type]["metric_fn"]
    result=[]
    submission,=folder.glob("submission*.csv")
    with submission.open(newline="") as f:
        for row in csv.DictReader(f):
            pos,arm=roster.pop(row["ID"])
            result.append(dict(pos=pos,arm=arm,score=metric([row["Prediction"]],[rows[pos]["outputs"]])))
    assert not roster and len(result)==len(c["arms"])*2
    with next(folder.glob("summary*.csv")).open(newline="") as f:
        summary=list(csv.reader(f))
    assert abs(sum(r["score"] for r in result)/len(result)-float(summary[2][1])) <= .011
    (out/"official_items.json").write_text(json.dumps(result,indent=2)+"\n")


def run(c):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from kv_selection.evidence import prepare_item
    from kv_selection.replay import Replay
    from RULER.pred_pipeline.inference import set_seed
    out=Path(c["output"])
    set_seed(c["seed"])
    tokenizer=AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    assert tokenizer.is_fast and c["prompt_mode"]=="chat_with_answer_prefix"
    task=c["task"]
    with (Path(c["data_root"])/task/"131072.jsonl").open() as f:
        rows=[json.loads(s) for s in itertools.islice(f,5)]
    items=[]
    with gzip.open(out/"decoded_labels.jsonl.gz","wt") as f:
        for i,row in enumerate(rows):
            item=prepare_item(row,tokenizer,Path(c["qa_root"]),i in c["item_positions"])
            f.write(json.dumps(dict(pos=i,**item.audit,spans=item.spans))+"\n")
            print("label/suffix audit",i,json.dumps(item.audit),flush=True)
            if i in c["item_positions"]:
                items.append(item)
    assert torch.cuda.is_available()
    assert "H100" in torch.cuda.get_device_name() and c["gpu"] == "h100:1"
    model=AutoModelForCausalLM.from_pretrained(c["model_root"],torch_dtype=torch.bfloat16,
          device_map={"":"cuda:0"},attn_implementation="sdpa",local_files_only=True).eval()
    assert model.config.model_type=="qwen3" and next(model.parameters()).dtype==torch.bfloat16
    print("GPU",torch.cuda.get_device_name(),flush=True)
    for pos,item in enumerate(items):
        references={}
        for arm in c["arms"]:
            if arm=="snap_mismatched" and "mismatched" not in item.branches:
                raise ValueError("no matched donor on the predeclared smoke item")
            ref={"all_visible":"dense_reference","snap_physical":"snap_correct","quest_mask":"quest8"}.get(arm)
            replay=Replay(model,item,arm,c,references.get(ref))
            record, trace=replay.run(tokenizer,c["cap"])
            if arm in ("dense_reference","snap_correct","quest8"):
                references[arm]=trace
            del replay,trace
            record.update(pos=pos,index=item.row["index"],task=task,input_sha256=item.audit["input_sha256"])
            with (out/"items.jsonl").open("a") as f:
                f.write(json.dumps(record)+"\n")
            print("finished",pos,arm,round(record["seconds"],2),"s",flush=True)
    evaluate(c,rows)
    with (out/"retained.sha256").open("w") as f:
        for p in sorted(out.rglob("*")):
            if p.is_file() and p.name not in ("retained.sha256","slurm.log"):
                print(sha(p),p.relative_to(out),file=f)


if __name__=="__main__":
    c=json.loads(Path(sys.argv[1]).read_text())
    array_id = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    try:
        verify(c)
        register(c,"running",array_id)
        run(c)
    except BaseException:
        register(c,"failed",array_id)
        raise
    register(c,"evaluated",array_id)
