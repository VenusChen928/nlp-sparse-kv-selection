"""Tabulate the 48 historical errors by explicit evidence access and replay correctness."""
import argparse
import csv
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"experiments/matched_replay"))
from preflight import sha

ACCESS = ("no_target_token", "fragment_only", "some_head_full")


def classify(mean_token, full):
    if not 0 <= full <= mean_token <= 1:
        raise ValueError("invalid visibility fraction")
    if full > 0:
        return "some_head_full"
    return "fragment_only" if mean_token > 0 else "no_target_token"


def summarize(run, output):
    native = ROOT/"results/failure_analysis/single3_snap_uuid_errors.csv"
    cfg = json.loads((run/"config.json").read_text())
    assert (cfg["task"],cfg["array_index"],cfg["arms"],cfg["n"]) == ("niah_single_3",10,["snap_correct"],50)
    assert cfg["protocol"]=="unified_replay" and sha(native)==cfg["native_errors_sha256"]
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        entry, = [r for r in csv.DictReader(f,delimiter="\t") if r["run_id"]==cfg["run_id"]]
    assert entry["config_sha256"]==sha(run/"config.json") and entry["status"]=="official_scored"
    with native.open() as f:
        historical = {int(r["subset_position"]):r for r in csv.DictReader(f)}
    with (run/"official/item_scores.csv").open() as f:
        rows = list(csv.DictReader(f))
        scores = {int(r["subset_position"]):(int(r["source_index"]),float(r["official_item_score"])) for r in rows}
    assert len(rows)==len(scores)==50 and all(r["arm"]=="snap_correct" for r in rows)
    with (run/"items.jsonl").open() as f:
        visibility = {}
        for r in map(json.loads,f):
            v = r["steps"][0]["visibility"]
            assert r["arm"]=="snap_correct" and cfg["input_identities"][str(r["pos"])]==[r["index"],r["input_sha256"]]
            visibility[r["pos"]] = (v["mean_token"], v["full"], v["union_full"])
    assert len(visibility)==50
    with (run/"single3_native_errors_replay.csv").open() as f:
        joined = list(csv.DictReader(f))
    assert len(historical)==len(joined)==48 and {int(r["subset_position"]) for r in joined}==set(historical)
    counts = Counter()
    for row in joined:
        pos = int(row["subset_position"])
        assert all(row[k]==v for k,v in historical[pos].items())
        assert cfg["input_identities"][str(pos)] == [int(row["source_index"]),row["input_sha256"]]
        assert scores[pos] == (int(row["source_index"]),float(row["replay_item_score"]))
        assert row["replay_run_id"]==cfg["run_id"]
        score = scores[pos][1]
        assert score in (0,100)
        mean, full, union = visibility[pos]
        assert (mean,full,union) == tuple(float(row[k]) for k in ("mean_token_coverage","full_span_head_fraction","union_full"))
        access = classify(mean,full)
        assert access==row["evidence_access"]
        counts[access,score] += 1
    with output.open("x",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["run_id","evidence_access_at_first_replay","still_wrong","rescued","native_errors"])
        for access in ACCESS:
            wrong, rescued = counts[access,0], counts[access,100]
            writer.writerow([cfg["run_id"],access,wrong,rescued,wrong+rescued])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    summarize(args.run,args.output)
