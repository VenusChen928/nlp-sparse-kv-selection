"""Exercise both new X2 masks for every sample, layer and query head before dispatch."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from campaign import ROOT, sha
sys.path.insert(0,str(ROOT/"src"))
from kv_selection.posthoc_masks import common_mask, positions, selection


def verify(geometry, out):
    rows=json.loads(geometry.read_bytes())
    audit=json.loads((ROOT/"results/gold_evidence/paired-audit/provenance.json").read_bytes())
    path, = (Path(p) for p in audit["inputs"] if "/qa_1/" in p and p.endswith("/131072/gold_inplace_mask.jsonl"))
    assert sha(path)==audit["inputs"][str(path)]
    with path.open() as f:
        oracle={r["source_row_position"]:r for r in map(json.loads,f)}
    report={"geometry_sha256":sha(geometry),"random_seed":42,"tasks":{}}
    for task,items in rows.items():
        denom=hits_lo=hits_hi=complete=sinks=0
        for row in items:
            fixed=common_mask(row)
            if task=="qa_1":
                # A token may straddle the boundary between the context and the
                # question. Recover the historical suffix using its exact mask hash.
                candidates=[]
                for start in (row["context_end"]-1,row["context_end"]):
                    mask=np.zeros(row["n"],dtype=bool)
                    mask[:row["prefix_end"]]=True
                    mask[positions(row["gold_spans"])]=True
                    mask[start:]=True
                    if hashlib.sha256(mask.tobytes()).hexdigest()==oracle[row["pos"]]["visibility_sha256"]:
                        candidates.append(np.flatnonzero(mask))
                assert candidates and all(np.array_equal(v,candidates[0]) for v in candidates)
                assert len(np.setdiff1d(candidates[0],fixed))==row["oracle_only"]
                assert len(np.setdiff1d(fixed,candidates[0]))==row["new_only"]
            assert len(fixed)==row["fixed_count"] and 0 in fixed and np.isin(np.arange(row["prefix_end"]),fixed).all()
            assert np.isin(np.arange(row["n"]-32,row["n"]),fixed).all()
            assert np.isin(positions(row["gold_spans"]),fixed).all()
            for layer in range(36):
                only=selection(row,"snap_g_only",layer,32,42)
                random=selection(row,"snap_g_random",layer,32,42)
                assert (only==fixed).all() and (random[:,:len(fixed)]==only).all()
                assert len(fixed)<=row["snap_width"]<=1920 and random.shape==(32,row["snap_width"])
                assert (np.diff(np.sort(random,axis=-1),axis=-1)>0).all()
                fill=random[:,len(fixed):]
                assert ((row["prefix_end"]<=fill)&(fill<row["context_end"])).all()
            denom+=row["prefix_end"]*36*32
            hits_lo+=row["prefix_hits_low"]
            hits_hi+=row["prefix_hits_high"]
            complete+=row.get("prefix_full_heads",0)
            sinks+=row.get("sink_heads",0)
        def limits(k):
            vals=[r[k] for r in items]
            return [min(vals),float(np.median(vals)),max(vals)]
        total=36*32*len(items)
        qa=task=="qa_1"
        report["tasks"][task]=dict(items=len(items),tested_heads_per_arm=total,budget_violations=0,
             snap_prefix_token_head_pct_bounds=[100*hits_lo/denom,100*hits_hi/denom],
             snap_entire_prefix_head_pct=None if qa else 100*complete/total,
             snap_sink_visible_head_pct=None if qa else 100*sinks/total,
             snap_protected_tail_pct=100, new_prefix_and_tail_pct=100,
             prefix_tokens_min_median_max=limits("prefix_end"),gold_tokens_min_median_max=limits("gold_count"),
             g_only_tokens_min_median_max=limits("fixed_count"),random_prompt_tokens=1920,
             oracle_only_min_median_max=limits("oracle_only") if qa else None,
             g_only_outside_oracle_min_median_max=limits("new_only") if qa else None)
    with out.open("x") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--geometry",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    verify(a.geometry,a.output)
