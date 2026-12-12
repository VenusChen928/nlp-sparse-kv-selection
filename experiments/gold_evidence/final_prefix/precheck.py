"""Certify every RQ3 starting mask against the corrected, officially scored parent."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from masks import masks, check

TASKS = ("qa_1", "niah_multikey_3")
GEOMETRY = ROOT / "results/posthoc/x2-geometry.json"
SOURCES = ROOT / "results/gold_evidence/correction/diagnostics/run-sources.json"
CERT = ROOT / "results/gold_evidence/final-prefix/mask-certificates.json"


def parent(task):
    return "dev-e5fix-20261211-" + task + ("-snap_gold" if task == "qa_1" else "-snap_gold_needle")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def certify(runs):
    geom = json.loads(GEOMETRY.read_bytes())
    sources = {r["run_id"]:r for r in json.loads(SOURCES.read_bytes())}
    with (ROOT / "results/gold_evidence/multikey3-sentence-fit.csv").open() as f:
        fit = {int(r["subset_position"]):r for r in csv.DictReader(f)}
    result = {}
    for task in TASKS:
        base = runs / parent(task)
        path = base / "items.jsonl"
        assert sha(path) == sources[base.name]["retained_files"]["items.jsonl"]
        with path.open() as f:
            old = {r["pos"]:(r["input_sha256"], r["prompt_sha256"], r["steps"][0]["selection_sha256"], r["eviction_audit"]["raw_sha256"]) for r in map(json.loads, f)}
        assert set(old) == set(range(50)) and len(geom[task]) == 50
        rows = []
        raw_dir = runs / f"dev-e5fix-20261211-{task}-snap_gold" / "visibility"
        for p, g in enumerate(geom[task]):
            assert g["pos"] == p and old[p][:2] == (g["input_sha256"], g["prompt_sha256"])
            row = {key:g[key] for key in ("pos","input_sha256","prompt_sha256","n","cut","prefix_end","context_end","snap_width","gold_spans")}
            row["value_span"] = row["gold_spans"][0]
            if task != "qa_1":
                s = fit[p]
                assert (s["input_sha256"], s["prompt_sha256"]) == old[p][:2]
                row["value_span"] = [int(s[k]) for k in ("value_start","value_end")]
            raw = np.load(raw_dir / f"{p:03}-original.npy", allow_pickle=False)
            assert raw.shape == (36, 32, 1920)
            raw_hash = hashlib.sha256(raw.astype("<i4",copy=False).tobytes()).hexdigest()
            assert raw_hash == old[p][3]
            initial, final = hashlib.sha256(), hashlib.sha256()
            outside = 0
            for layer in raw:
                a, b = masks(layer, row)
                check(layer, a, b, row)
                initial.update(a.astype("<i4",copy=False).tobytes())
                final.update(b.astype("<i4",copy=False).tobytes())
                outside += int(((b >= row["context_end"]) & (b < row["cut"])).sum())
            assert initial.hexdigest() == old[p][2], (task, p)
            rows.append(dict(row, original_sha256=raw_hash, corrected_gold_sha256=initial.hexdigest(),
                             final_sha256=final.hexdigest(), non_context_before_tail_slots=outside))
        result[task] = rows
        print(task, len(rows), "archived starting hashes matched; all 57,600 heads passed", flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    cert = certify(a.runs)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(cert, indent=2) + "\n")
