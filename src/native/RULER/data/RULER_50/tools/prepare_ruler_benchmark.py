#!/usr/bin/env python3
"""Create the task-first fixed RULER_50 benchmark subset."""

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List


PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from RULER.pred_pipeline.official_settings import RULER_DATASETS  # noqa: E402


DEFAULT_LENGTHS = (4096, 8192, 16384, 32768, 65536, 131072, 262144)


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_context_lengths(value: str) -> List[int]:
    return [int(item) for item in parse_csv(value)]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build task-first RULER_50.")
    parser.add_argument("--source-root", default="RULER/data/official")
    parser.add_argument("--output-root", default="RULER/data/RULER_50")
    parser.add_argument("--context-lengths", default=",".join(str(x) for x in DEFAULT_LENGTHS))
    parser.add_argument("--datasets", default=",".join(RULER_DATASETS))
    parser.add_argument("--samples-per-file", type=int, default=50)
    parser.add_argument(
        "--selection",
        choices=["stratified_midpoint", "uniform_start", "first"],
        default="stratified_midpoint",
    )
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_jsonl(path: Path) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    with path.open("r", encoding="utf-8") as fin:
        for line_no, line in enumerate(fin, start=1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{line_no}") from exc
    return rows


def write_jsonl(path: Path, rows: Iterable[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", encoding="utf-8") as fout:
        for row in rows:
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
    temp_path.replace(path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fin:
        for chunk in iter(lambda: fin.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def selected_positions(total: int, count: int, selection: str) -> List[int]:
    if count <= 0:
        raise ValueError("--samples-per-file must be positive")
    if total < count:
        raise ValueError(f"Cannot select {count} rows from only {total} rows")
    if selection == "first":
        return list(range(count))
    if selection == "uniform_start":
        return [math.floor(i * total / count) for i in range(count)]
    return [math.floor((i + 0.5) * total / count) for i in range(count)]


def main() -> None:
    args = parse_args()
    source_root = Path(args.source_root)
    output_root = Path(args.output_root)
    context_lengths = parse_context_lengths(args.context_lengths)
    datasets = parse_csv(args.datasets)

    requested = [
        (
            dataset,
            context_length,
            source_root / dataset / f"{context_length}.jsonl",
            output_root / dataset / f"{context_length}.jsonl",
        )
        for dataset in datasets
        for context_length in context_lengths
    ]
    missing_paths = [
        source_path for _, _, source_path, _ in requested if not source_path.exists()
    ]
    if missing_paths and not args.allow_missing:
        missing_text = "\n".join(str(path) for path in missing_paths)
        raise FileNotFoundError(f"Missing RULER files:\n{missing_text}")
    existing_outputs = [
        output_path for _, _, _, output_path in requested if output_path.exists()
    ]
    if existing_outputs and not args.overwrite:
        raise FileExistsError(
            f"{len(existing_outputs)} requested output file(s) already exist; pass --overwrite"
        )
    output_root.mkdir(parents=True, exist_ok=True)

    existing_manifest_path = output_root / "manifest.json"
    existing_manifest: Dict[str, object] = {}
    if args.overwrite and existing_manifest_path.exists():
        existing_manifest = json.loads(existing_manifest_path.read_text(encoding="utf-8"))
    requested_keys = {(dataset, context_length) for dataset, context_length, _, _ in requested}
    retained_entries = [
        item
        for item in existing_manifest.get("files", [])
        if (str(item.get("dataset")), int(item.get("context_length"))) not in requested_keys
        and Path(str(item.get("output_path", ""))).exists()
    ]
    manifest_lengths = sorted(
        set(context_lengths)
        | {int(item.get("context_length")) for item in retained_entries}
    )
    manifest_datasets = list(datasets)
    for item in retained_entries:
        dataset = str(item.get("dataset"))
        if dataset not in manifest_datasets:
            manifest_datasets.append(dataset)

    manifest: Dict[str, object] = {
        "created_utc": utc_now(),
        "source_root": str(source_root),
        "output_root": str(output_root),
        "source_layout": "<task>/<context_length>.jsonl",
        "output_layout": "<task>/<context_length>.jsonl",
        "row_fields_added": ["task"],
        "task_field": "Each JSONL row has task equal to its parent task directory.",
        "context_lengths": manifest_lengths,
        "datasets_requested": manifest_datasets,
        "samples_per_file": args.samples_per_file,
        "selection": args.selection,
        "files": retained_entries,
        "missing_files": [],
    }

    for dataset, context_length, source_path, output_path in requested:
        if not source_path.exists():
            manifest["missing_files"].append(str(source_path))
            if args.allow_missing:
                print(f"[prepare_ruler_benchmark] missing, skipped: {source_path}")
                continue
            continue

        rows = read_jsonl(source_path)
        positions = selected_positions(len(rows), args.samples_per_file, args.selection)
        sampled = []
        for pos in positions:
            row = {"task": dataset}
            row.update({key: value for key, value in rows[pos].items() if key != "task"})
            sampled.append(row)
        write_jsonl(output_path, sampled)
        manifest["files"].append(
            {
                "dataset": dataset,
                "context_length": context_length,
                "source_path": str(source_path),
                "output_path": str(output_path),
                "source_rows": len(rows),
                "sampled_rows": len(sampled),
                "source_sha256": sha256_file(source_path),
                "output_sha256": sha256_file(output_path),
                "source_positions": positions,
                "source_indices": [
                    row.get("index", pos) for pos, row in zip(positions, sampled)
                ],
            }
        )
        print(
            f"[prepare_ruler_benchmark] wrote {output_path} "
            f"rows={len(sampled)} from source_rows={len(rows)}"
        )

    dataset_order = {dataset: position for position, dataset in enumerate(manifest_datasets)}
    manifest["files"].sort(
        key=lambda item: (
            dataset_order[str(item["dataset"])],
            int(item["context_length"]),
        )
    )

    missing = manifest["missing_files"]
    manifest_path = output_root / "manifest.json"
    manifest_temp = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    manifest_temp.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    manifest_temp.replace(manifest_path)

    source_manifest = source_root / "official_generation_manifest.json"
    if source_manifest.exists():
        snapshot_path = output_root / "source_official_generation_manifest.json"
        snapshot_temp = snapshot_path.with_suffix(snapshot_path.suffix + ".tmp")
        snapshot_temp.write_bytes(source_manifest.read_bytes())
        snapshot_temp.replace(snapshot_path)

    expected = len(requested)
    print(
        f"[prepare_ruler_benchmark] complete requested={expected} "
        f"manifest_files={len(manifest['files'])} "
        f"missing={len(missing)} manifest={output_root / 'manifest.json'}"
    )


if __name__ == "__main__":
    main()
