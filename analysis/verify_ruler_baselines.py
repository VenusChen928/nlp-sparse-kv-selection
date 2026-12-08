"""Check the RULER baseline score tables using the submitted postprocessed predictions."""

import csv
import json
import runpy
from collections import defaultdict
from pathlib import Path

import yaml

from export_ruler_baselines import BASELINES, LENGTHS, PROJECT, digest


def csv_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def verify():
    records = {entry["use"]: entry for entry in
               json.loads((PROJECT / "provenance/upstream.json").read_text())["files"]}
    manifest_bytes = (PROJECT / "provenance/ruler50_manifest.json").read_bytes()
    if digest(manifest_bytes) != records["benchmark_subset_manifest"]["sha256"]:
        raise ValueError("Prepared benchmark manifest differs from the recorded digest")
    manifest = json.loads(manifest_bytes)
    tasks = manifest["datasets_requested"]
    positions = {(cell["dataset"], cell["context_length"]): cell["source_positions"]
                 for cell in manifest["files"]}
    metric_file = PROJECT / "src/native" / records["official_metric"]["path"]
    metrics = runpy.run_path(str(metric_file))["TASKS"]
    task_specs = yaml.safe_load((metric_file.parents[2] / "synthetic.yaml").read_text())
    run_ids = {method: Path(records[key]["path"]).parent.name for method, key in BASELINES.items()}

    cells = {}
    means = defaultdict(list)
    for task in tasks:
        samples = defaultdict(dict)
        for row in csv_rows(PROJECT / f"results/ruler_baselines/predictions/{task}.csv"):
            length, pos = int(row["context_length"]), int(row["subset_position"])
            if (row["task"] != task or length not in LENGTHS or not 0 <= pos < 50
                    or pos in samples[length]
                    or int(row["official_pool_position"]) != positions[task, length][pos]):
                raise ValueError(f"Invalid or duplicate sample: {task}, {length}, {pos}")
            samples[length][pos] = row
        metric = metrics[task_specs[task]["task"]]["metric_fn"]
        for length in LENGTHS:
            if len(samples[length]) != 50:
                raise ValueError(f"Expected 50 predictions per configuration for {task}, {length}")
            rows = [samples[length][pos] for pos in range(50)]
            refs = [json.loads(row["references_json"]) for row in rows]
            for method, run_id in run_ids.items():
                score = metric([row[method] for row in rows], refs)
                cells[method, run_id, task, length] = (len(rows), score)
                means[method, run_id, length].append(score)

    table_root = PROJECT / "results/ruler_baselines"
    cell_rows = csv_rows(table_root / "scores_by_task_length.csv")
    for row in cell_rows:
        key = row["method"], row["native_run_id"], row["task"], int(row["context_length"])
        if cells.pop(key) != (int(row["n"]), float(row["ruler_score"])):
            raise ValueError(f"Cell differs from recorded table: {key}")
    mean_rows = csv_rows(table_root / "scores_by_length.csv")
    for row in mean_rows:
        key = row["method"], row["native_run_id"], int(row["context_length"])
        scores = means.pop(key)
        expected = len(scores), len(scores) * 50, round(sum(scores) / len(scores), 4)
        if expected != (int(row["tasks"]), int(row["n"]), float(row["macro_mean_ruler_score"])):
            raise ValueError(f"Macro mean differs from recorded table: {key}")
    if cells or means:
        raise ValueError("Missing rows in the submitted score tables")
    print(f"Verified {len(cell_rows) * 50:,} predictions, {len(cell_rows)} cell scores "
          f"and {len(mean_rows)} macro means.")


if __name__ == "__main__":
    verify()
