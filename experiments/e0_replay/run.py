"""Run the registered two-item E0 smoke without invoking an evaluator."""
import gzip
import itertools
import json
import os
from pathlib import Path
import sys

from preflight import ROOT, NATIVE, verify, register, sha

sys.path[:0] = [str(ROOT/"src"),str(NATIVE)]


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
    if c["score"] != "disabled":
        raise ValueError("E0 smoke permits diagnostics only")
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
    register(c,"smoke_completed_unscored",array_id)
