"""Run registered E0 smoke or qualification items under the verified configuration."""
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
    from qualification import REFERENCES, check_budget, finish, inspect_pair
    out=Path(c["output"])
    qualify = c["experiment"] == "E0 qualification"
    set_seed(c["seed"])
    tokenizer=AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    assert tokenizer.is_fast and c["prompt_mode"]=="chat_with_answer_prefix"
    task=c["task"]
    positions = set(c["label_positions"] + c["item_positions"])
    with (Path(c["data_root"])/task/"131072.jsonl").open() as f:
        rows = {pos:json.loads(s) for pos,s in enumerate(itertools.islice(f,max(positions)+1)) if pos in positions}
    items=[]
    with gzip.open(out/"decoded_labels.jsonl.gz","wt") as f:
        for i,row in rows.items():
            item=prepare_item(row,tokenizer,Path(c["qa_root"]),i in c["item_positions"])
            f.write(json.dumps(dict(pos=i,**item.audit,spans=item.spans))+"\n")
            print("label/suffix audit",i,json.dumps(item.audit),flush=True)
            if item.audit["flags"]:
                raise ValueError(f"label audit failed on row {i}: {item.audit['flags']}")
            if i in c["item_positions"]:
                items.append((i,item))
    assert torch.cuda.is_available()
    assert "H100" in torch.cuda.get_device_name() and c["gpu"] == "h100:1"
    model=AutoModelForCausalLM.from_pretrained(c["model_root"],torch_dtype=torch.bfloat16,
          device_map={"":"cuda:0"},attn_implementation="sdpa",local_files_only=True).eval()
    assert model.config.model_type=="qwen3" and next(model.parameters()).dtype==torch.bfloat16
    print("GPU",torch.cuda.get_device_name(),flush=True)
    records, pairs = {}, []
    for pos,item in items:
        references={}
        for arm in c["arms"]:
            hold = os.environ.get("E0_ARRAY_HOLD")
            if qualify and hold and Path(hold).exists():
                raise RuntimeError(f"array halted: {Path(hold).read_text()}")
            if arm=="snap_mismatched" and "mismatched" not in item.branches:
                raise ValueError("no matched donor on the predeclared smoke item")
            ref=(REFERENCES if qualify else {"all_visible":"dense_reference","snap_physical":"snap_correct","quest_mask":"quest8"}).get(arm)
            replay=Replay(model,item,arm,c,references.get(ref))
            record, trace=replay.run(tokenizer,c["cap"])
            if arm in ("dense_reference","snap_correct","quest8"):
                references[arm]=trace
            del replay,trace
            record.update(pos=pos,index=item.row["index"],task=task,input_sha256=item.audit["input_sha256"])
            with (out/"items.jsonl").open("a") as f:
                f.write(json.dumps(record)+"\n")
            print("finished",pos,arm,round(record["seconds"],2),"s",flush=True)
            if qualify:
                records[pos,arm] = record
                check_budget(c, item, record)
                if ref:
                    pair = inspect_pair(pos, arm, record, records[pos,ref], c["formal_tolerances"])
                    pairs.append(pair)
                    if pair["hard_failures"]:
                        if hold:
                            Path(hold).touch()
                        finish(c, rows, records, pairs)
                if arm == "quest_frozen":
                    assert record["steps"][0]["selection_sha256"] == records[pos,"quest8"]["steps"][0]["selection_sha256"]
    if qualify:
        assert len(records) == c["n"] * len(c["arms"])
        finish(c, rows, records, pairs)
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
    except BaseException as error:
        register(c,"failed",array_id)
        if c["experiment"] == "E0 qualification" and os.environ.get("E0_ARRAY_HOLD"):
            marker = Path(os.environ["E0_ARRAY_HOLD"])
            if not marker.exists() or not marker.stat().st_size:
                marker.write_text(f"{array_id} {c['run_id']}: {error}\n")
        raise
    register(c,"qualification_completed_for_review" if c["experiment"] == "E0 qualification" else "smoke_completed_unscored",array_id)
