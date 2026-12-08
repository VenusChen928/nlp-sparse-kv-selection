"""Summarize five registered smoke runs from explicit artifact directories."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
from statistics import mean

PANEL = {
    "niah_multikey_2": ["all_visible","snap_correct","quest8","snap_blind","snap_mismatched"],
    "niah_multikey_3": ["all_visible","snap_correct","quest8","quest16","snap_gold","snap_random"],
    "niah_multivalue": ["all_visible","snap_correct","quest8","quest_frozen"],
    "cwe": ["all_visible","snap_correct","quest8","snap_blind","quest16"],
    "qa_1": ["all_visible","snap_correct","quest8","snap_blind","quest_frozen"],
}
PAIRS = {"all_visible":"dense_reference","snap_physical":"snap_correct","quest_mask":"quest8"}


def assess(root, registry):
    cfg=json.loads((root/"config.json").read_text())
    reg=registry[cfg["run_id"]]
    assert reg["config_sha256"] == hashlib.sha256((root/"config.json").read_bytes()).hexdigest()
    assert reg["code_revision"] == cfg["code_revision"] and reg["split"] == cfg["split"]
    task=cfg["task"]
    with gzip.open(root/"decoded_labels.jsonl.gz","rt") as f:
        labels=[json.loads(line) for line in f]
    predictions=[json.loads(line) for line in (root/"items.jsonl").read_text().splitlines()]
    scores={(r["pos"],r["arm"]):r["score"] for r in json.loads((root/"official_items.json").read_text())}
    items={(r["pos"],r["arm"]):r for r in predictions}
    assert len(items)==len(predictions)==len(cfg["arms"])*2 and set(items)==set(scores)
    comparisons=[]
    accounting=[]
    needle=[]
    for i in cfg["item_positions"]:
        for arm,ref in PAIRS.items():
            a,b=items[i,arm],items[i,ref]
            hashes=[(s.get("selection_sha256"),t.get("selection_sha256"))
                    for s,t in zip(a["steps"],b["steps"])]
            common=len(a["deltas"])
            selection_match = all(left==right for left,right in hashes[:common])
            diffs=a["deltas"]
            comparisons.append(dict(pos=i,index=a["index"],arm=arm,ref=ref,common_steps=common,
                token_equal=a["tokens"]==b["tokens"],answer_equal=a["pred"]==b["pred"],
                first_diff=next((j for j,(x,y) in enumerate(itertools.zip_longest(a["tokens"],b["tokens"])) if x!=y),None),
                first_tokens=[a["tokens"][0],b["tokens"][0]],score_equal=scores[i,arm]==scores[i,ref],
                scores=[scores[i,arm],scores[i,ref]],selection_equal=selection_match,
                max_delta=max(d["max"] for d in diffs),max_mean=max(d["mean"] for d in diffs),
                flags=[d for d in diffs if d["max"]>1 or d["mean"]>.15 or not d["same_argmax"]]))
        if (i,"needle_present") in items:
            a,b=items[i,"needle_present"],items[i,"needle_removed"]
            needle.append(dict(pos=i,index=a["index"],first=[a["tokens"][0],b["tokens"][0]],
                          answers=[a["pred"],b["pred"]],changed=a["pred"]!=b["pred"] or a["tokens"][0]!=b["tokens"][0],
                          full=[a["steps"][0]["visibility"]["full"],b["steps"][0]["visibility"]["full"]]))
        for family in (["snap_correct","snap_blind","snap_mismatched","snap_physical","snap_gold",
                        "snap_random","needle_present","needle_removed"],
                       ["quest8","quest_mask","quest16","quest_frozen"]):
            arms=[a for a in family if (i,a) in items]
            anchor=items[i,arms[0]]
            for arm in arms:
                a=items[i,arm]
                for step,s in enumerate(a["steps"]):
                    assert s["sparse_layers"]==(34 if arm.startswith("quest") else 36) and s["query_heads"]==32
                    assert s["prompt_per_layer_head"] <= 1920 and s["total_per_layer_head"]<=2048
                    assert s["generated_per_layer_head"]==step
                    assert s["dense_per_layer_head"]==(labels[i]["actual_prompt_tokens"]+step if arm.startswith("quest") else 0)
                    assert s["prompt_per_layer_head"]==anchor["steps"][0]["prompt_per_layer_head"]
            accounting.append((i,arms,anchor["steps"][0]["prompt_per_layer_head"]))
        if (i,"quest_frozen") in items:
            dyn,fro=items[i,"quest8"],items[i,"quest_frozen"]
            assert dyn["steps"][0]["selection_sha256"]==fro["steps"][0]["selection_sha256"]
            assert dyn["tokens"][0]==fro["tokens"][0]
    for (pos,arm),r in items.items():
        assert r["prompt_sha256"]==labels[pos]["generation_prompt_sha256"]
    costs={}
    for arm in cfg["arms"]:
        pair=[items[i,arm] for i in (0,1)]
        costs[arm]=dict(seconds=[r["seconds"] for r in pair],
                        allocated=[r["allocated_gib"] for r in pair],reserved=[r["reserved_gib"] for r in pair])
    return dict(run_id=cfg["run_id"],task=task,config_sha256=reg["config_sha256"],
        manifest_sha256=reg["manifest_sha256"],code_revision=reg["code_revision"],data_sha256=cfg["data_sha256"],
        labels=[dict(pos=r["pos"],index=r["index"],flags=r["flags"],
                     roles={key:sum(s["role"]==key for s in r["spans"]) for key in {s["role"] for s in r["spans"]}},
                     suffix_lengths=r["suffix_lengths"]) for r in labels],
        comparisons=comparisons,ceilings=accounting,needle=needle,costs=costs,
        panel_gpu_hours=sum(mean(costs[a]["seconds"])*50/3600 for a in PANEL[task]))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--runs",nargs="+",type=Path,required=True)
    p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    with args.registry.open() as f:
        registry={r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    result=[assess(path,registry) for path in args.runs]
    assert len({r["task"] for r in result})==len(result)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
