"""Summarize official corrected outcomes, the frozen error taxonomy and trace provenance."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
from classify_native_failures import classify as classify_qa, evidence
from corrected_e5_primary import roster
from e5_needle_results import classify as classify_uuid
from posthoc_prefix import REPEATED
from report_inputs import Inputs, csvread, dumpcsv


def summarize(root, out):
    data = Inputs(root)
    batch = roster(root / "e5-correction-20261211/tasks.tsv")
    assert len(batch) == 10 and all(data.registry[c["run_id"]]["status"] == "official_scored" for _,_,_,c in batch)
    groups = defaultdict(list)
    errors, provenance = [], []
    for _, task, _, c in batch:
        rid = c["run_id"]
        arm, = c["arms"]
        scores = {int(r["subset_position"]):r for r in csvread(data.raw(rid, "official/item_scores.csv"))}
        official = {int(r["ID"].split("/")[-2]):r["Prediction"] for r in csvread(data.raw(rid, "official/submission.csv"))}
        with data.raw(rid, f"official/{task}.jsonl").open() as f:
            source = {int(r["others"]["id"].split("/")[-2]):r for r in map(json.loads, f)}
        with data.raw(rid, "items.jsonl").open() as f:
            seen = set()
            for trace in map(json.loads, f):
                p = trace["pos"]
                assert p not in seen and trace["index"] == int(scores[p]["source_index"]) == source[p]["index"]
                assert c["input_identities"][str(p)] == [trace["index"], trace["input_sha256"]]
                seen.add(p)
                score = float(scores[p]["official_item_score"])
                first = trace["steps"][0]["visibility"]["full"]
                assert all(s.get("visibility", {}).get("full", first) == first for s in trace["steps"])
                if arm != "snap_random":
                    assert first == 1
                groups[c["split"], task, arm].append((p, score, first, trace["cap_hit"]))
                if score == 0:
                    src = source[p]
                    ev = evidence(task, src)
                    kind = (classify_qa(task, official[p], src["outputs"], ev)[1] if task == "qa_1"
                            else classify_uuid(official[p], src["outputs"][0], ev["donors"]))
                    errors.append(dict(split=c["split"], task=task, arm=arm, subset_position=p, category=kind,
                                       repeated_raw_output=int(bool(REPEATED.search(trace["pred"].strip().lower())))))
            assert seen == set(scores) == set(official) == set(source) == set(c["item_positions"])
        reg = data.registry[rid]
        provenance.append(dict(run_id=rid, split=c["split"], task=task, arm=arm, job_id=reg["job_id"],
                               config_sha256=reg["config_sha256"], inference_revision=c["code_revision"],
                               data_sha256=c["data_sha256"], manifest_sha256=c["manifest_sha256"],
                               retained_files={f:data.files[data.raw(rid, f)][0] for f in
                                               ("config.json","items.jsonl","official/item_scores.csv","official/submission.csv",f"official/{task}.jsonl")}))
    rows = []
    for (split, task, arm), group in groups.items():
        p, score, full, cap = np.array(group).T
        n = 50 if split == "RULER_50_development" else 150
        assert len(group) == n and set(p) == set(range(n))
        rows.append(dict(split=split, task=task, arm=arm, n=n, official_score=score.mean(), correct=int(sum(score==100)),
                         wrong=int(sum(score==0)), full_target_and_wrong=int(sum((score==0)&(full==1))),
                         first_and_across_full_pct=100*full.mean(), cap_hits=int(sum(cap))))
    counts = Counter((r["split"], r["task"], r["arm"], r["category"]) for r in errors)
    dumpcsv(out / "arm-scores.csv", rows)
    dumpcsv(out / "error-items.csv", errors)
    dumpcsv(out / "error-counts.csv", [dict(split=s, task=t, arm=a, category=k, count=v) for (s,t,a,k),v in sorted(counts.items())])
    (out / "run-sources.json").write_text(json.dumps(provenance, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    summarize(args.runs.resolve(), args.output.resolve())
