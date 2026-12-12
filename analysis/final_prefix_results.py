"""Audit the final RQ3 scores, matched masks, error categories and paired comparisons."""
import argparse
import csv
import json
import runpy
from collections import Counter
from pathlib import Path

import yaml

from classify_native_failures import classify as classify_qa, evidence
from e5_needle_results import classify as classify_uuid
from matched_development import paired
from posthoc_prefix import REPEATED
from report_inputs import DEV, FINAL_PREFIX, MK, RESTORED, ROOT, Inputs, digest, dumpcsv, name


def analyze(runs, output):
    inputs = Inputs(runs)
    cert_path = ROOT / "results/gold_evidence/final-prefix/mask-certificates.json"
    certificates = json.loads(cert_path.read_bytes())
    tasks = ("qa_1", MK)
    roster = {task: name(task, FINAL_PREFIX, DEV)[0] for task in tasks}
    assert all(inputs.registry[rid]["status"] == "official_scored" for rid in roster.values())
    comparisons, errors, summaries, sources = [], [], [], []
    for task, rid in roster.items():
        c = json.loads(inputs.raw(rid, "config.json").read_bytes())
        reg = inputs.registry[rid]
        assert c["code_revision"] == reg["code_revision"] and c["split"] == "RULER_50_development"
        assert c["mask_certificate_sha256"] == digest(cert_path) and c["item_positions"] == list(range(50))
        assert c["protocol"] == "unified_replay" and c["length"] == 131072 and c["prompt_limit"] == 1920
        g = inputs.items(task, FINAL_PREFIX)
        parent = inputs.items(task, RESTORED)
        original = inputs.items(task, "snap_correct")
        random = inputs.items(task, "snap_g_random")
        gold_only = inputs.items(task, "snap_g_only")
        source = inputs.evidence(task, FINAL_PREFIX, DEV)
        cert = {r["pos"]:r for r in certificates[task]}
        assert set(cert) == set(source) == set(g)
        # Re-score the official postprocessed strings using the pinned metric.
        metric = Path(c["metric"])
        task_class = yaml.safe_load((metric.parents[2]/"synthetic.yaml").read_text())[task]["task"]
        score_fn = runpy.run_path(str(metric))["TASKS"][task_class]["metric_fn"]
        error_counts = Counter()
        full_heads = 0
        seen = set()
        with inputs.raw(rid, "items.jsonl").open() as f:
            for r in map(json.loads, f):
                p = r["pos"]
                assert p not in seen
                seen.add(p)
                row, audit, item = cert[p], r["prefix_match_audit"], g[p]
                assert (row["input_sha256"],row["prompt_sha256"]) == (r["input_sha256"],r["prompt_sha256"])
                assert row["original_sha256"] == audit["original_sha256"] == original[p]["sha"]
                assert row["corrected_gold_sha256"] == audit["corrected_gold_sha256"] == parent[p]["sha"]
                assert row["final_sha256"] == audit["final_sha256"] == item["sha"]
                assert (audit["prefix_complete_heads"],audit["gold_complete_heads"],audit["width"]) == (1152,1152,1920)
                random_audit = random[p]["audit"]
                assert random_audit["prefix_full"] == random_audit["gold_full"] == 1
                assert random_audit["gold_tokens"] == sum(hi-lo for lo,hi in row["gold_spans"])
                assert random_audit["gold_tokens"] + random_audit["other_prompt_tokens"] == audit["width"]
                assert all(s["prompt_per_layer_head"]==1920 and s["generated_per_layer_head"]==j
                           for j,s in enumerate(r["steps"]))
                assert all(v==1 for v in item["full"])
                full_heads += audit["gold_complete_heads"]
                refs = source[p]["outputs"]
                assert score_fn([item["pred"]],[refs]) == item["official_score"]
                if item["official_score"] == 0:
                    ev = evidence(task,source[p])
                    kind = (classify_qa(task,item["pred"],refs,ev)[1] if task=="qa_1"
                            else classify_uuid(item["pred"],refs[0],ev["donors"]))
                    error_counts[kind] += 1
                    errors.append(dict(task=task,arm=FINAL_PREFIX,subset_position=p,category=kind,
                                       repeated_raw_output=int(bool(REPEATED.search(item["raw"].strip().lower())))))
        assert seen == set(range(50)) and full_heads == 57600
        with inputs.raw(rid,f"official/summary-{task}.csv").open() as f:
            summary = dict(csv.reader(f))
        score = sum(r["official_score"] for r in g.values()) / len(g)
        wrong = sum(r["official_score"]==0 for r in g.values())
        assert summary["Tasks"]==task and float(summary["Score"])==score and summary["Nulls"]=="0/50"
        assert sum(error_counts.values())==wrong
        summaries.append(dict(task=task,arm=FINAL_PREFIX,n=len(g),official_score=score,correct=len(g)-wrong,
                              wrong=wrong,head_observations=full_heads,full_gold_heads=full_heads,
                              full_prefix_heads=full_heads,prompt_tokens_per_head=1920,
                              full_gold_and_wrong=wrong))
        for key, other in ((RESTORED,parent),("snap_g_random",random),("snap_g_only",gold_only),("snap_correct",original)):
            comparisons.append(dict(task=task,left=FINAL_PREFIX,right=key,**paired(g,other,binary=True)))
        sources.append(dict(run_id=rid, job_id=reg["job_id"], split=c["split"], protocol=c["protocol"],
                            data_sha256=c["data_sha256"], manifest_sha256=c["manifest_sha256"],
                            code_revision=c["code_revision"], config_sha256=reg["config_sha256"],
                            mask_certificate_sha256=c["mask_certificate_sha256"],
                            retained_files={f:inputs.files[inputs.raw(rid,f)][0] for f in
                                            ("config.json","items.jsonl","official/item_scores.csv","official/submission.csv",
                                             f"official/{task}.jsonl",f"official/summary-{task}.csv")}))
    output.mkdir(parents=True,exist_ok=True)
    counts = Counter((r["task"],r["category"]) for r in errors)
    dumpcsv(output/"error-counts.csv",[dict(task=t,arm=FINAL_PREFIX,category=k,count=v) for (t,k),v in sorted(counts.items())])
    dumpcsv(output/"error-items.csv", errors)
    dumpcsv(output/"paired.csv", comparisons)
    dumpcsv(output/"arm-scores.csv", summaries)
    (output/"run-sources.json").write_text(json.dumps(sources,indent=2)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    analyze(a.runs.resolve(),a.output.resolve())
