"""Rebuild native RULER_50 tables from saved official exports using CPU only."""

import argparse
import csv
import hashlib
import io
import json
import re
import runpy
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml


PROJECT = Path(__file__).resolve().parents[1]
LENGTHS = (4096, 8192, 16384, 32768, 65536, 131072)
BASELINES = {
    "FullKV": "fullkv_official",
    "Random KV Drop": "random_kv_official",
    "StreamingLLM postprefill": "streaming_postprefill_official",
    "SnapKV": "snapkv_official",
    "Quest p8": "quest_p8_official",
    "Quest p16": "quest_p16_official",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def table(header, records):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(records)
    return buffer.getvalue()


def rebuild(legacy):
    lock = json.loads((PROJECT / "provenance/upstream.json").read_text())
    pinned = {item["use"]: item for item in lock["files"] if item["root"] == "LEGACY_ROOT"}
    sources = {}
    expected = {item["path"]: item["sha256"] for item in pinned.values()}

    def read(path):
        data = (legacy / path).read_bytes()
        actual = digest(data)
        name = str(path)
        if name in expected and actual != expected[name]:
            raise ValueError(f"Input differs from upstream lock: {name}")
        sources[name] = actual
        return data

    manifest = json.loads(read(pinned["benchmark_subset_manifest"]["path"]))
    tasks = manifest["datasets_requested"]
    if len(set(tasks)) != 13:
        raise ValueError("Expected 13 distinct RULER tasks")
    samples = {}
    paired = {}
    for cell in manifest["files"]:
        task, length = cell["dataset"], cell["context_length"]
        if length not in LENGTHS:
            continue
        path = cell["output_path"]
        data = read(path)
        if sources[path] != cell["output_sha256"]:
            raise ValueError(f"Prepared cell differs from benchmark manifest: {path}")
        for pos, line in enumerate(data.splitlines()):
            row = json.loads(line)
            identity = task, length, pos
            input_hash = digest(row["input"].encode())
            samples[identity] = (row["index"], row["outputs"], input_hash)
            paired[identity] = [
                task, length, pos, cell["source_positions"][pos], row["index"], input_hash,
                json.dumps(row["outputs"], ensure_ascii=False),
            ]
    if len(samples) != 3900:
        raise ValueError("Expected 3900 benchmark samples")

    metric_file = Path(pinned["official_metric"]["path"])
    read(metric_file)
    metrics = runpy.run_path(str(legacy / metric_file))["TASKS"]
    task_specs = yaml.safe_load(read(metric_file.parents[2] / "synthetic.yaml"))
    cells, means = [], []
    configs = {}
    for method, key in BASELINES.items():
        directory = Path(pinned[key]["path"]).parent
        run_id = directory.name
        export = json.loads(read(directory / "export_manifest.json"))
        if export["run_id"] != run_id or export["problems"] or export["total_rows"] != 3900:
            raise ValueError(f"Incomplete or mismatched official export: {run_id}")
        config = read(directory.parents[1] / "pred" / f"{run_id}.config.jsonl")
        configs[f"provenance/native_configs/{run_id}.config.jsonl"] = config.decode()
        summary_csv = dict((row[0], row[1:]) for row in csv.reader(
            io.StringIO(read(directory / "summary.csv").decode())))
        official = dict(zip(summary_csv["Tasks"], map(float, summary_csv["Score"]), strict=True))
        # The official submission contains postprocessed predictions. Some older IDs
        # repeat, so validate export order as well as source identity and reference.
        submission = defaultdict(list)
        for row in csv.DictReader(io.StringIO(read(directory / "submission.csv").decode())):
            submission[row["Task"]].append(row)
        scores_by_length = defaultdict(list)
        for task in tasks:
            metric = metrics[task_specs[task]["task"]]["metric_fn"]
            predictions, answers = [], []
            groups = defaultdict(list)
            seen = set()
            lines = read(directory / f"{task}.jsonl").splitlines()
            for line, scored in zip(lines, submission[task], strict=True):
                row = json.loads(line)
                meta = row["others"]
                length, pos = meta["context_length"], meta["source_row_position"]
                sample_key = task, length, pos
                fingerprint = (row["index"], row["outputs"], digest(row["input"].encode()))
                if (meta["task"] != task or sample_key in seen or fingerprint != samples[sample_key]
                        or meta["source_index"] != row["index"] or str(meta["id"]) != scored["ID"]):
                    raise ValueError(f"Sample identity mismatch: {run_id}, {sample_key}")
                pred = scored["Prediction"]
                if pred != re.sub(r"[\x00-\x1f]", "\n", row["pred"].strip()).strip():
                    raise ValueError(f"Postprocessed prediction mismatch: {run_id}, {sample_key}")
                seen.add(sample_key)
                paired[sample_key].append(pred)
                groups[length].append((pred, row["outputs"]))
                predictions.append(pred)
                answers.append(row["outputs"])
            if len(seen) != 300 or metric(predictions, answers) != official[task]:
                raise ValueError(f"Official 300-row score mismatch: {run_id}, {task}")
            for length in LENGTHS:
                if len(groups[length]) != 50:
                    raise ValueError(f"Incomplete cell: {run_id}, {task}, {length}")
                preds, refs = zip(*groups[length])
                score = metric(preds, refs)
                cells.append((method, run_id, task, length, 50, score))
                scores_by_length[length].append(score)
        for length, scores in scores_by_length.items():
            means.append((method, run_id, length, len(scores), 650, round(sum(scores) / len(scores), 4)))

    outputs = {
        **configs,
        "provenance/ruler_baseline_inputs.sha256": "".join(
            f"{sha}  {path}\n" for path, sha in sorted(sources.items())),
        "results/ruler_baselines/scores_by_task_length.csv": table(
            ("method", "native_run_id", "task", "context_length", "n", "ruler_score"), cells),
        "results/ruler_baselines/scores_by_length.csv": table(
            ("method", "native_run_id", "context_length", "tasks", "n", "macro_mean_ruler_score"), means),
    }
    manifest_path = "provenance/ruler_baseline_inputs.sha256"
    if (PROJECT / manifest_path).exists() and (PROJECT / manifest_path).read_text() != outputs[manifest_path]:
        raise ValueError("Native baseline inputs differ from the recorded checksums")
    columns = ("task", "context_length", "subset_position", "official_pool_position",
               "source_index", "input_sha256", "references_json", *BASELINES)
    for task in tasks:
        rows = (paired[task, length, pos] for length in LENGTHS for pos in range(50))
        outputs[f"results/ruler_baselines/predictions/{task}.csv"] = table(columns, rows)
    for path, contents in outputs.items():
        target = PROJECT / path
        if target.exists() and target.read_text() == contents:
            continue
        target.parent.mkdir(exist_ok=True, parents=True)
        with NamedTemporaryFile("w", dir=target.parent, delete=False) as out:
            out.write(contents)
        temp = Path(out.name)
        temp.chmod(0o644)
        temp.replace(target)
    print(f"Verified {len(cells)} cells, {len(means)} method-length means, {len(sources)} source files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-root", type=Path, required=True)
    rebuild(parser.parse_args().legacy_root)
