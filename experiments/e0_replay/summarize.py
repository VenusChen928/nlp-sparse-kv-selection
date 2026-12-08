"""Summarize an unscored E0 smoke. The output contains no suffix-arm scores."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

PAIRS = {"all_visible": "dense_reference", "snap_physical": "snap_correct", "quest_mask": "quest8"}


def summarize(root, registry, output):
    raw = (root / "config.json").read_bytes()
    cfg = json.loads(raw)
    with registry.open() as f:
        run, = [r for r in csv.DictReader(f, delimiter="\t") if r["run_id"] == cfg["run_id"]]
    assert hashlib.sha256(raw).hexdigest() == run["config_sha256"]
    assert run["experiment"] == cfg["experiment"] == "E0 smoke" and cfg["score"] == "disabled"
    assert run["code_revision"] == cfg["code_revision"] and run["manifest_sha256"] == cfg["manifest_sha256"]
    assert run["split"] == cfg["split"] and Path(run["output_path"]).resolve() == root.resolve()
    with gzip.open(root / "decoded_labels.jsonl.gz", "rt") as f:
        labels = {a["pos"]: a for a in map(json.loads, f)}
    with (root / "items.jsonl").open() as f:
        records = list(map(json.loads, f))
    items = {(r["pos"], r["arm"]): r for r in records}
    assert len(records) == len(items) == len(cfg["item_positions"]) * len(cfg["arms"])
    comparisons, ablations, costs = [], [], []
    for pos in cfg["item_positions"]:
        lab = labels[pos]
        for arm in cfg["arms"]:
            r = items[pos,arm]
            assert r["task"] == cfg["task"] and r["index"] == lab["index"]
            assert r["input_sha256"] == lab["input_sha256"] and r["prompt_sha256"] == lab["generation_prompt_sha256"]
            assert len(r["tokens"]) == len(r["steps"]) > 0
            for step,s in enumerate(r["steps"]):
                if "sparse_layers" in s:
                    assert s["prompt_per_layer_head"] <= cfg["prompt_limit"]
                    assert s["generated_per_layer_head"] == step and s["total_per_layer_head"] <= cfg["budget"]
                    if arm.startswith(("snap_", "needle_")):
                        assert s["prompt_per_layer_head"] == cfg["snap_voted"]+cfg["snap_protected"]
            costs.append(dict(task=cfg["task"], pos=pos, arm=arm, seconds=r["seconds"],
                              allocated_gib=r["allocated_gib"], reserved_gib=r["reserved_gib"]))
        for arm,ref in PAIRS.items():
            lhs,rhs = items[pos,arm],items[pos,ref]
            deltas = lhs["deltas"]
            assert deltas and [d["step"] for d in deltas] == list(range(len(deltas)))
            selection_equal = None
            if arm != "all_visible":
                compare_steps = range(len(deltas)) if arm == "quest_mask" else [0]
                selection_equal = all(lhs["steps"][s]["selection_sha256"] == rhs["steps"][s]["selection_sha256"]
                                      for s in compare_steps)
            comparisons.append(dict(pos=pos,source_index=lab["index"],backend=arm,reference=ref,
                first_ids=[lhs["tokens"][0],rhs["tokens"][0]],answer_equal=lhs["pred"]==rhs["pred"],
                token_sequence_equal=lhs["tokens"]==rhs["tokens"],position_ids_equal=selection_equal,
                common_prefix_steps=deltas))
        if (pos,"needle_present") in items:
            gold={s["expected"] for s in lab["spans"] if s["role"]=="target"}
            before,after=items[pos,"needle_present"],items[pos,"needle_removed"]
            # A literal leading-answer check is sufficient for the numeric pilot.
            # Save the decoded pair for human inspection on all needle types.
            check={}
            if cfg["task"]=="niah_multikey_2":
                for name,entry in (("present",before),("removed",after)):
                    match=re.search(r"(?<!\w)\d{7}(?!\w)",entry["pred"].splitlines()[0]) if entry["pred"].strip() else None
                    check[name+"_leading_value"]=match[0] if match else None
                    check[name+"_matches_gold"]=bool(match and match[0] in gold)
            ablations.append(dict(pos=pos, source_index=lab["index"], gold=sorted(gold), **check,
                answers=[before["pred"],after["pred"]],first_ids=[before["tokens"][0],after["tokens"][0]],
                full_visibility=[r["steps"][0]["visibility"]["full"] for r in (before,after)]))
    output.write_text(json.dumps(dict(run=run,task=cfg["task"],comparisons=comparisons,
                                      ablations=ablations,costs=costs),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("run","registry","output"):
        p.add_argument("--"+key,required=True,type=Path)
    args=p.parse_args()
    summarize(args.run,args.registry,args.output)
