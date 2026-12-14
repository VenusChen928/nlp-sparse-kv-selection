"""Export identity-paired official scores for the already published report comparisons."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from primary_tests import ARMS
from report_inputs import DEV, ROOT, name, RESTORED, csvread
from report_panels import LABELS, task as display_task

PRIMARY_DIR = ROOT/"results/gold_evidence/correction/primary"


def export(runs, output):
    sources = {r["source_file"]:r["sha256"] for r in csvread(ROOT/"exhibits/data/source-digests.csv")}
    for r in json.loads((ROOT/"results/gold_evidence/final-prefix/run-sources.json").read_bytes()):
        for filename, sha in r["retained_files"].items():
            path = f"artifacts/{r['run_id']}/{filename}"
            assert path not in sources or sources[path] == sha
            sources[path] = sha
    with (ROOT/"provenance/runs/registry.tsv").open() as registry:
        for record in csv.DictReader(registry,delimiter="\t"):
            sources[f"artifacts/{record['run_id']}/config.json"] = record["config_sha256"]
    for catalog, trace_key in (("matched_development", "traces_sha256"), ("posthoc", "trace_sha256")):
        for r in json.loads((ROOT/"results"/catalog/"provenance.json").read_bytes())["runs"]:
            for filename,key in (("items.jsonl",trace_key),("official/item_scores.csv","item_scores_sha256")):
                path = f"artifacts/{r['run_id']}/{filename}"
                assert path not in sources or sources[path] == r[key]
                sources[path] = r[key]
    entries = {}
    for split in ("development","confirmation"):
        for r in json.loads((PRIMARY_DIR/split/"provenance.json").read_bytes())["runs"]:
            rid = r["run_id"]
            arm = rid.split(r["task"]+"-")[-1].split("-s")[0]
            assert (r["task"],arm) in ARMS
            entries[rid] = (split, r["task"],arm)
            for rel, field in (("config.json","config_sha256"),("items.jsonl","traces_sha256"),
                               ("official/item_scores.csv","item_scores_sha256")):
                source = f"artifacts/{rid}/{rel}"
                assert source not in sources or sources[source] == r[field]
                sources[source] = r[field]
    tasks = ("qa_1","niah_single_3","niah_multikey_2","niah_multikey_3")
    for r in csvread(ROOT/"exhibits/data/T-exploratory.csv"):
        t, = [t for t in tasks if display_task(t)==r["Task"]]
        for label in (r["Left"],r["Right"]):
            arm, = [k for k,v in LABELS.items() if v==label]
            rid, = name(t,arm,DEV)
            actual = ("snap_gold" if t == "qa_1" else "snap_gold_needle") if arm==RESTORED else arm
            entries[rid] = ("development",t,actual)
    records = []
    for rid, (split,t,arm) in sorted(entries.items()):
        base = runs/rid
        def checked(rel):
            path = base/rel
            with path.open("rb") as f:
                assert hashlib.file_digest(f,"sha256").hexdigest() == sources[f"artifacts/{rid}/{rel}"], path
            return path
        cfg = json.loads(checked("config.json").read_bytes())
        assert cfg["arms"] == [arm] and cfg["task"] == t and cfg["n"] == 50
        scores = {int(r["subset_position"]):r for r in csvread(checked("official/item_scores.csv"))}
        seen = set()
        with checked("items.jsonl").open() as stream:
            for r in map(json.loads,stream):
                p = r["pos"]
                item = scores[p]
                assert p not in seen and r["arm"] == item["arm"] == arm
                assert cfg["input_identities"][str(p)] == [r["index"],r["input_sha256"]]
                assert int(item["source_index"])==r["index"]
                seen.add(p)
                records.append(dict(stage=split,task=t,arm=arm,run_id=rid,subset_position=p,
                                    source_index=r["index"],input_sha256=r["input_sha256"],
                                    prompt_sha256=r["prompt_sha256"],official_score=item["official_item_score"]))
        assert sorted(seen)==sorted(scores)==cfg["item_positions"]
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("w",newline="") as f:
        w = csv.DictWriter(f,fieldnames=records[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    print(f"Exported {len(records)} official item scores from {len(entries)} published run segments.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    export(a.runs,a.output)
