"""Run one registered H100 array element and communicate its verdict via the exit status."""
import gzip
import itertools
import json
import os
from pathlib import Path
import sys

from matrix import MATCHED
from preflight import ROOT, NATIVE, verify, register, sha
from qualification import REFERENCES, check_budget, finish, official_scores

sys.path[:0] = [str(ROOT/"src"), str(NATIVE)]


def prepared_items(c, rows, tok):
    from kv_selection.evidence import prepare_item
    dev = c["experiment"] in MATCHED
    suffix = (any(a in ("snap_blind", "snap_mismatched") for a in c["arms"])
              or (c["task"]=="niah_multikey_2" and "snap_correct" in c["arms"]))
    with gzip.open(Path(c["output"])/"decoded_labels.jsonl.gz","xt") as audit:
        for pos,row in rows.items():
            item = prepare_item(row,tok,Path(c["qa_root"]),suffix and pos in c["item_positions"],
                                measure_prefix=c.get("eviction_policy") == "lowest_eligible_pooled_vote")
            if item.audit["flags"]:
                raise ValueError(f"{c['task']} row {pos} label audit: {item.audit['flags']}")
            if c["input_identities"][str(pos)] != [row["index"], item.audit["input_sha256"]]:
                raise ValueError(f"{c['task']} row {pos} identity changed")
            data = dict(pos=pos, **item.audit)
            if not dev:
                data["spans"] = item.spans
            elif c["task"].startswith("niah_"):
                data["targets"] = [{k:s[k] for k in ("start","end","expected")} for s in item.spans if s["role"]=="target"]
            audit.write(json.dumps(data)+"\n")
            if pos in c["item_positions"]:
                yield pos,item


def run(c, replay_factory=None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from kv_selection.replay import Replay
    from RULER.pred_pipeline.inference import set_seed
    out = Path(c["output"])
    qualify = c["experiment"] == "E0 qualification"
    dev = c["experiment"] in MATCHED
    set_seed(c["seed"])
    tok = AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    assert tok.is_fast and c["prompt_mode"] == "chat_with_answer_prefix"
    task = c["task"]
    positions = set(c["label_positions"] + c["item_positions"])
    with (Path(c["data_root"])/task/"131072.jsonl").open() as f:
        rows = {p:json.loads(s) for p,s in enumerate(itertools.islice(f,max(positions)+1)) if p in positions}
    assert torch.cuda.is_available() and "H100" in torch.cuda.get_device_name() and c["gpu"] == "h100:1"
    model = AutoModelForCausalLM.from_pretrained(c["model_root"],torch_dtype=torch.bfloat16,
          device_map={"":"cuda:0"},attn_implementation="sdpa",local_files_only=True).eval()
    assert model.config.model_type=="qwen3" and next(model.parameters()).dtype==torch.bfloat16
    refs = REFERENCES if qualify else {"all_visible":"dense_reference","snap_physical":"snap_correct","quest_mask":"quest8"}
    records = {}
    with (out/"items.jsonl").open("x") as items_file:
        for pos,item in prepared_items(c,rows,tok):
            references = {}
            for arm in c["arms"]:
                try:
                    replay = (replay_factory or Replay)(model,item,arm,c,references.get(refs.get(arm)))
                    rec, trace = replay.run(tok,c["cap"])
                    if not dev and arm in refs.values():
                        references[arm] = trace
                    del replay,trace
                    rec.update(pos=pos,index=item.row["index"],task=task,input_sha256=item.audit["input_sha256"],prompt_tokens=len(item.ids))
                    items_file.write(json.dumps(rec)+"\n")
                    items_file.flush()
                    if not qualify:
                        check_budget(c,len(item.ids),rec)
                    records[pos,arm] = rec
                    if qualify and arm == "quest_frozen":
                        if rec["steps"][0]["selection_sha256"] != records[pos,"quest8"]["steps"][0]["selection_sha256"]:
                            raise ValueError("Quest Frozen and Dynamic first selections differ")
                    print("finished",pos,arm,round(rec["seconds"],2),"s",flush=True)
                except Exception as error:
                    raise RuntimeError(f"{task} row {pos}, arm {arm}: {error}") from error
    if len(records) != len(c["arms"])*c["n"]:
        raise ValueError("incomplete inference output")
    if qualify:
        finish(c,rows,records)
    elif dev:
        scores = official_scores(c,rows,records)
        if (task,c["arms"][0]) == ("niah_single_3","snap_correct"):
            from single3 import join_native_errors
            join_native_errors(c, rows, records, scores)
    with (out/"retained.sha256").open("x") as f:
        for p in sorted(out.rglob("*")):
            if p.is_file() and p.name not in ("retained.sha256","slurm.log"):
                print(sha(p),p.relative_to(out),file=f)


if __name__=="__main__":
    c = json.loads(Path(sys.argv[1]).read_text())
    job = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    try:
        verify(c)
        register(c,"running",job)
        run(c)
    except BaseException as error:
        (Path(c["output"])/"failure.json").write_text(json.dumps(dict(run_id=c["run_id"],reason=str(error)))+"\n")
        register(c,"failed",job)
        raise
    status = {"E0 smoke":"smoke_completed_unscored", "E0 qualification":"qualification_passed",
              **dict.fromkeys(MATCHED,"official_scored")}
    register(c,status[c["experiment"]],job)
