"""Analyze the four final development cells with paired, unadjusted exact tests."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

import numpy as np

from classify_native_failures import classify as classify_qa, evidence
from e5_needle_results import classify as classify_uuid
from matched_development import ROOT, paired, sha, write_table
from posthoc_development import ARMS, TASKS, load_run, rid_for

GOLD, CORRECT = "snap_gold_prefix", "snap_correct_prefix"
CELLS = [("qa_1", GOLD), (TASKS[2], GOLD), (TASKS[0], CORRECT), (TASKS[2], CORRECT)]
REPEATED = re.compile(r"(\S)\1{5,}|(\S(?:[^\n]{0,78}\S))(?:\s*\2){2,}")


def average(group, key):
    return float(np.mean([r[key] for r in group.values()]))


def analyze(root, out):
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]: r for r in csv.DictReader(f, delimiter="\t")}
    if any(registry.get(rid_for(t, a), {}).get("status") != "official_scored" for t, a in CELLS):
        raise ValueError("All four prefix elements must complete official scoring before analysis.")
    geom = ROOT / "results/posthoc/x2-geometry.json"
    geometry = json.loads(geom.read_bytes())
    groups, sources, audit_by_task, metadata = {}, {}, {}, []
    def load(t, a):
        if (t, a) not in groups:
            groups[t, a], meta = load_run(root, t, a, registry, geometry)
            metadata.append(meta)
        return groups[t, a]

    comparisons, evictions, errors, rq3 = [], [], [], []
    for t, a in CELLS:
        left = load(t, a)
        original = load(t, "snap_correct")
        controls = ("g_snap", "snap_g_only", "snap_g_random") if a == GOLD else ("snap_correct", "quest8")
        ctrl = load(t, controls[0])
        cfg = json.loads((root / rid_for(t, a) / "config.json").read_bytes())
        if t not in sources:
            path = Path(cfg["data_root"]) / t / "131072.jsonl"
            assert sha(path) == cfg["data_sha256"]
            with path.open() as f:
                sources[t] = list(map(json.loads, f))
        audit = []
        for p, item in sorted(left.items()):
            d = item["prefix_audit"]
            assert d["snap_correct_sha256"] == original[p]["selection_hash"]
            assert d["control_sha256"] == ctrl[p]["selection_hash"] and d["prefix_full"] == 1
            assert d["layer_heads"] == 36*32
            audit.append((d["layer_heads"], d["snap_correct_sink_heads"], d["snap_correct_full_heads"]))
            if a == GOLD:
                assert d["gold_full"] == item["first"] == 1 and d["gold_tokens"] == geometry[t][p]["gold_count"]
            else:
                lost = d["heads_losing_complete_target"]
                assert lost == round((original[p]["first"] - item["first"])*d["layer_heads"])
                distinct = d["distinct_evicted_target_positions"]
                assert distinct == len(set(d["evicted_target_position_ids"]))
                assert d["evicted_target_token_slots"] >= max(distinct, lost)
                evictions.append(dict(task=t, subset_position=p, removed_distinct_positions=distinct,
                    removed_target_layer_head_slots=d["evicted_target_token_slots"], lost_full_heads=lost,
                    removed_original_ids=" ".join(map(str, d["evicted_target_position_ids"])),
                    modified_score=item["official_score"], original_score=original[p]["official_score"],
                    quest_dynamic_score=load(t, "quest8")[p]["official_score"]))
        if t in audit_by_task:
            assert audit_by_task[t] == audit
        audit_by_task[t] = audit
        for b in controls:
            right = load(t, b)
            stats = paired(left, right, True)
            comparisons.append(dict(task=t, arm=a, reference=b, **stats,
                first_target_full_pct=100*average(left,"first"), across_target_full_pct=100*average(left,"across"),
                reference_first_sparse_pct=100*average(right,"first"), reference_across_sparse_pct=100*average(right,"across"),
                reference_dense_layers=right[0]["dense"]))

    for (t, a), group in list(groups.items()):
        for p, item in group.items():
            if item["official_score"] == 100:
                continue
            src = sources[t][p]
            ev = evidence(t, src)
            kind = (classify_qa(t, item["prediction"], src["outputs"], ev)[1] if t == "qa_1"
                    else classify_uuid(item["prediction"], src["outputs"][0], ev["donors"]))
            # Check the full decoded generation, even when an official submission suppresses later text.
            repeats = bool(REPEATED.search(item["raw_prediction"].strip().lower()))
            errors.append(dict(task=t, arm=a, subset_position=p, category=kind, repeated_raw_output=int(repeats)))
    for t in ("qa_1", TASKS[2]):
        rq3.append(dict(task=t, **{a:average(load(t, a), "official_score")
                        for a in ("snap_g_only", "snap_g_random", "g_snap", GOLD)}))
    matrix = [dict(task=t, **{a:average(load(t, a), "official_score") for a in ARMS},
                   snap_correct_prefix=average(load(t, CORRECT), "official_score") if (t, CORRECT) in CELLS else "")
              for t in TASKS]
    prefix = []
    for t in (*TASKS, "cwe"):
        if t not in audit_by_task:
            prefix.append(dict(task=t, verified_items=0, layer_heads="", position_zero_pct="", entire_prefix_pct="",
                               source="Selection hashes only. No reusable per-head IDs or new prefill."))
            continue
        audit = audit_by_task[t]
        heads, sinks, full = map(int, np.sum(audit, axis=0))
        prefix.append(dict(task=t, verified_items=len(audit), layer_heads=heads, position_zero_pct=100*sinks/heads,
                           entire_prefix_pct=100*full/heads, source="Hash-matched Snap Correct prefill."))
    counts = Counter((r["task"],r["arm"],r["category"]) for r in errors)
    error_counts = [dict(task=t, arm=a, category=k, count=n) for (t,a,k),n in sorted(counts.items())]
    repeated = Counter((r["task"], r["arm"]) for r in errors if r["repeated_raw_output"])
    for row in comparisons:
        row["arm_repeated_misses"] = repeated[row["task"],row["arm"]]
        row["reference_repeated_misses"] = repeated[row["task"],row["reference"]]
    totals = []
    for t in (TASKS[0], TASKS[2]):
        rows = [r for r in evictions if r["task"] == t]
        totals.append(dict(task=t, n=len(rows), removed_distinct_item_positions=sum(r["removed_distinct_positions"] for r in rows),
                           removed_target_layer_head_slots=sum(r["removed_target_layer_head_slots"] for r in rows),
                           lost_full_heads=sum(r["lost_full_heads"] for r in rows),
                           items_with_any_eviction=sum(r["removed_distinct_positions"]>0 for r in rows),
                           items_losing_full_heads=sum(r["lost_full_heads"]>0 for r in rows)))
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in (("paired",comparisons),("rq3",rq3),("static-versus-refresh",matrix),("snap-anchor-prefix",prefix),
                       ("x5-target-evictions",evictions),("x5-target-eviction-totals",totals),
                       ("error-items",errors),("error-counts",error_counts)):
        write_table(out / (name+".csv"), rows)
    (out/"provenance.json").write_text(json.dumps(dict(split="RULER_50_development", length=131072,
        post_hoc_exploratory=True, geometry_sha256=sha(geom), runs=metadata), indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--runs", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args=p.parse_args()
    analyze(args.runs.resolve(), args.output)
