"""Reproduce the historical verdict and apply the December 9 rule to the same CPU inputs."""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments/matched_replay"))
from preflight import sha
from qualification import AMENDED_RULE, OLD_RULE, verdict


def readjudicate(path, entry):
    cfg = json.loads(path.read_text())
    out = path.parent
    assert sha(path) == entry["config_sha256"] and cfg["manifest_sha256"] == entry["manifest_sha256"]
    assert cfg["experiment"] == "E0 qualification" and cfg["formal_tolerances"]["allowed_first_divergence"] == OLD_RULE
    with (out / "items.jsonl").open() as f:
        items = list(map(json.loads, f))
    records = {(r["pos"], r["arm"]): r for r in items}
    assert len(records) == len(items)
    scores = {}
    score_path = out / "official/item_scores.csv"
    with score_path.open() as f:
        for row in csv.DictReader(f):
            pos, arm = int(row["subset_position"]), row["arm"]
            r = records[pos, arm]
            assert int(row["source_index"]) == r["index"]
            assert cfg["input_identities"][str(pos)] == [r["index"], r["input_sha256"]]
            assert (pos, arm) not in scores
            scores[pos, arm] = float(row["official_item_score"])
    original = out / "qualification.json"
    old = verdict(cfg, records, scores)
    assert old == json.loads(original.read_text()), f"cannot reproduce original verdict for {path}"
    cfg["formal_tolerances"]["allowed_first_divergence"] = AMENDED_RULE
    result = verdict(cfg, records, scores)
    return dict(task=cfg["task"], run_id=cfg["run_id"], job_id=entry["job_id"],
                config_sha256=sha(path), manifest_sha256=cfg["manifest_sha256"], code_revision=cfg["code_revision"],
                split=cfg["split"], protocol=cfg["protocol"], rule=AMENDED_RULE,
                input_hashes={p.name:sha(p) for p in (original, score_path, out / "items.jsonl")},
                original_passed=old["passed"], original_tie_flips=old["tie_flips"], **result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("table", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]: r for r in csv.DictReader(f, delimiter="\t")}
    with args.table.open() as f:
        results = [readjudicate(Path(path), registry[Path(path).parent.name])
                   for _, _, path in csv.reader(f, delimiter="\t")]
    assert {r["task"] for r in results} == {"niah_multikey_3", "niah_multivalue", "cwe", "qa_1"} and len(results) == 4
    with args.output.open("x") as f:
        json.dump(results, f, indent=2, allow_nan=False)
        f.write("\n")
    for r in results:
        print(r["task"], r["passed"], r["tie_flips"], r["warnings"], r["max_logit_delta"], r["peak_mean_logit_delta"])
    return int(not all(r["passed"] for r in results))


if __name__ == "__main__":
    sys.exit(main())
