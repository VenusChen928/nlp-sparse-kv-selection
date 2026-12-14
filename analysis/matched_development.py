"""Export official item scores and matched comparisons for completed 128K runs.

Example: python matched_development.py --stage development --table /study/artifacts/.../tasks.tsv
--output /study/artifacts/.../analysis. Use --completed-only for a partial snapshot.
"""
import argparse
import csv
import gzip
import json
from math import comb
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"experiments/matched_replay"), str(ROOT), str(ROOT/"baselines")]
from matrix import CELLS, DEV
from preflight import sha

# Each difference is left minus right. Estimate paired effects within task.
CONTRASTS = [
    ("E1", "primary", "niah_multikey_2", "snap_correct", "snap_blind"),
    ("E1", "primary", "niah_multikey_2", "snap_correct", "snap_mismatched"),
    ("E1", "contrast", "cwe", "snap_correct", "snap_blind"),
    ("E1", "transfer", "qa_1", "snap_correct", "snap_blind"),
    ("E2", "primary", "niah_multivalue", "quest8", "quest_frozen"),
    ("E2", "contrast", "qa_1", "quest8", "quest_frozen"),
    ("E3", "primary", "niah_multikey_3", "quest8", "quest16"),
    ("E3", "contrast", "niah_single_3", "quest8", "quest16"),
    ("E5", "primary", "niah_multikey_3", "snap_gold", "snap_random"),
    ("E5", "anchor", "niah_multikey_3", "snap_gold", "snap_correct"),
    ("E5", "anchor", "niah_multikey_3", "snap_random", "snap_correct"),
]
METRICS = ("mean_token", "full", "distractor_fraction_of_visible_prompt")


def write_table(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


@lru_cache(maxsize=1)
def tokenizer(checkpoint):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(checkpoint, local_files_only=True)


def dense_visibility(spans, n):
    if not any(s["role"] == "target" for s in spans):
        raise ValueError("missing evidence")
    exposed = np.zeros(n, dtype=bool)
    for s in spans:
        if s["role"].startswith("distractor"):
            exposed[s["start"]:s["end"]] = True
    for s in spans:
        if s["role"] == "target":
            exposed[s["start"]:s["end"]] = False
    return np.array([1., 1., exposed.mean()])


def read_run(cfg, reg):
    run = Path(cfg["output"])
    positions = cfg["item_positions"]
    expected = {(p,a) for p in positions for a in cfg["arms"]}
    with gzip.open(run/"decoded_labels.jsonl.gz", "rt") as f:
        labels = {r["pos"]:r for r in map(json.loads, f)}
    scores = {}
    official = Path(cfg["evaluation_root"])
    with (official/"item_scores.csv").open() as f:
        for row in csv.DictReader(f):
            p, arm = int(row["subset_position"]), row["arm"]
            assert int(row["source_index"]) == cfg["input_identities"][str(p)][0] and (p,arm) not in scores
            scores[p,arm] = float(row["official_item_score"])
    assert set(scores) == expected and all(0 <= v <= 100 for v in scores.values())
    with (official/f"summary-{cfg['task']}.csv").open() as f:
        header, *values = csv.reader(f)
        pooled = dict(values)
    assert pooled["Tasks"] == cfg["task"] and abs(float(pooled["Score"])-np.mean(list(scores.values()))) <= .010001
    source = None
    dense_stats = {}
    seen = set()
    rows = []
    with (run/"items.jsonl").open() as f:
        for r in map(json.loads, f):
            p, arm = r["pos"], r["arm"]
            label = labels[p]
            assert (p,arm) in expected and (p,arm) not in seen and not label["flags"]
            seen.add((p,arm))
            assert [r["index"],r["input_sha256"]] == cfg["input_identities"][str(p)]
            assert (r["task"],r["prompt_sha256"],r["prompt_tokens"]) == (cfg["task"],label["generation_prompt_sha256"],label["actual_prompt_tokens"])
            steps = r["steps"]
            assert len(steps) == len(r["tokens"]) > 0
            if arm in ("dense_reference", "all_visible"):
                if p not in dense_stats:
                    spans = label.get("spans")
                    if spans is None:
                        # The dense development runner stores prompt hashes but omits distractor labels.
                        from kv_selection.evidence import prepare_item
                        if source is None:
                            path = Path(cfg["data_root"])/cfg["task"]/f"{cfg['length']}.jsonl"
                            assert sha(path) == cfg["data_sha256"]
                            with path.open() as src:
                                source = list(map(json.loads,src))
                        item = prepare_item(source[p], tokenizer(cfg["tokenizer_root"]), Path(cfg["qa_root"]), False)
                        assert not item.audit["flags"] and item.audit["generation_prompt_sha256"] == r["prompt_sha256"]
                        spans = item.spans
                    dense_stats[p] = dense_visibility(spans, r["prompt_tokens"])
                first = avg = dense_stats[p]
            else:
                measures = [s["visibility"] for s in steps if "visibility" in s]
                dynamic = arm.startswith("quest") and arm != "quest_frozen"
                assert "visibility" in steps[0] and len(measures) == (len(steps) if dynamic else 1)
                matrix = np.array([[v[k] for k in METRICS] for v in measures])
                first, avg = matrix[0], matrix.mean(axis=0)
            assert np.all((first>=0)&(first<=1)) and np.all((avg>=0)&(avg<=1))
            row = dict(task=cfg["task"],arm=arm,subset_position=p,source_index=r["index"],
                       input_sha256=r["input_sha256"],prompt_sha256=r["prompt_sha256"],
                       run_id=cfg["run_id"],official_score=scores[p,arm],tokens=len(steps),cap_hit=int(r["cap_hit"]))
            for tag, numbers in (("first", first),("step_mean",avg)):
                row.update({f"{tag}_{k}":float(v) for k,v in zip(METRICS,numbers)})
            rows.append(row)
    assert seen == expected
    meta = {k:reg[k] for k in ("run_id","config_sha256","code_revision","split","manifest_sha256","job_id")}
    meta.update(task=cfg["task"], protocol=cfg["protocol"], data_sha256=cfg["data_sha256"],
                item_scores_sha256=sha(official/"item_scores.csv"), traces_sha256=sha(run/"items.jsonl"))
    return rows, meta


def paired(left, right, binary):
    assert set(left) == set(right) and left
    positions = sorted(left)
    for p in positions:
        for key in ("source_index","input_sha256","prompt_sha256"):
            assert left[p][key] == right[p][key]
    a, b = [np.array([group[p]["official_score"] for p in positions]) for group in (left,right)]
    delta = a-b
    wins, losses = int(sum(delta>0)), int(sum(delta<0))
    draws = np.random.default_rng(42).choice(delta, size=(10000,len(delta)), replace=True).mean(axis=1)
    low, high = np.quantile(draws,[.025,.975])
    if binary:
        assert (set(a) | set(b)) <= {0.,100.}
        discordant = wins + losses
        tail = sum(comb(discordant,i) for i in range(min(wins,losses)+1))
        exact_p = min(1., 2*tail / 2**discordant)
    return dict(n=len(delta), wins=wins, losses=losses, ties=len(delta)-wins-losses,
                left_mean=a.mean(),right_mean=b.mean(),delta_points=delta.mean(),
                ci95_low=low,ci95_high=high,
                mcnemar_exact_p=exact_p if binary else "")


def main(args):
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    records, provenance, omitted = [], [], []
    with args.table.open() as f:
        configs = list(csv.reader(f,delimiter="\t"))
    allowed = DEV if args.stage=="development" else "E0 qualification"
    indices = [int(row[0]) for row in configs]
    assert indices == (list(range(28)) if allowed==DEV else [1,2,3,4])
    for idx, task, raw_path in configs:
        path = Path(raw_path)
        cfg = json.loads(path.read_text())
        reg = registry[cfg["run_id"]]
        assert sha(path)==reg["config_sha256"] and cfg["experiment"]==allowed
        assert cfg["array_index"]==int(idx) and cfg["task"]==task and cfg["protocol"]=="unified_replay"
        assert cfg["split"]==reg["split"]=="RULER_50_development" and cfg["length"]==131072
        assert cfg["manifest_sha256"]==reg["manifest_sha256"] and cfg["code_revision"]==reg["code_revision"]
        if allowed==DEV:
            assert CELLS[int(idx)] == (task,cfg["arms"][0]) and cfg["n"]==50
            if reg["status"]!="official_scored":
                if not args.completed_only:
                    raise ValueError(f"{cfg['run_id']} is {reg['status']}")
                omitted.append(cfg["run_id"])
                continue
        items, meta = read_run(cfg,reg)
        records.extend(items)
        provenance.append(meta)
    groups = defaultdict(dict)
    for row in records:
        items = groups[row["task"],row["arm"]]
        p = row["subset_position"]
        assert p not in items
        items[p] = row
    summaries, comparisons = [], []
    for (task,arm), group in groups.items():
        items = list(group.values())
        out = dict(task=task,arm=arm,n=len(items),run_id=items[0]["run_id"])
        for key in ("official_score","cap_hit",*(f"{tag}_{k}" for tag in ("first","step_mean") for k in METRICS)):
            out[key] = np.mean([r[key] for r in items])
        if arm in ("snap_correct","quest8"):
            anchor = "all_visible"
        elif arm.startswith("snap_"):
            anchor = "snap_correct"
        elif arm.startswith("quest"):
            anchor = "quest8"
        else:
            anchor = ""
        out["anchor"] = anchor
        out["delta_vs_anchor"] = ""
        if (task,anchor) in groups:
            ref = groups[task,anchor]
            assert set(ref)==set(group)
            for p,r in group.items():
                assert (r["input_sha256"],r["prompt_sha256"]) == (ref[p]["input_sha256"],ref[p]["prompt_sha256"])
            out["delta_vs_anchor"] = np.mean([r["official_score"]-ref[p]["official_score"] for p,r in group.items()])
        summaries.append(out)
    anchors = [("anchor","descriptive",task,arm,"all_visible") for task,arm in CELLS if arm in ("snap_correct","quest8")]
    for experiment, purpose, task, left, right in CONTRASTS + anchors:
        if (task,left) in groups and (task,right) in groups:
            stats = paired(groups[task,left],groups[task,right],task not in ("niah_multivalue","cwe"))
            comparisons.append(dict(experiment=experiment,purpose=purpose,task=task,left=left,right=right,**stats))
    args.output.mkdir(parents=True,exist_ok=False)
    write_table(args.output/"official_items.csv", records)
    write_table(args.output/"arms.csv", summaries)
    write_table(args.output/"paired.csv", comparisons)
    info = dict(stage=args.stage, runs=provenance, omitted=omitted, seed=42, paired_bootstrap_draws=10000,
                interval="two-sided 95% percentile, left minus right, paired item resampling",
                aggregation="Equal items. First replay step and within-item mean over generated steps. Static selections carry forward. "
                            "Sparse visibility excludes dense Quest layers. FullKV exposes every prompt position.")
    (args.output/"provenance.json").write_text(json.dumps(info,indent=2)+"\n")
    print(f"{len(records)} official item scores, {len(summaries)} arm summaries, {len(comparisons)} paired contrasts")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--table",required=True,type=Path)
    p.add_argument("--stage",choices=("development","e0"),required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--completed-only",action="store_true")
    main(p.parse_args())
