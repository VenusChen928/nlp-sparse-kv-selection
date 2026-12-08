#!/usr/bin/env python3
"""Validate full official-code sources and their deterministic RULER_50 subset."""

import argparse
import json
import math
from pathlib import Path
from typing import Dict, List, Tuple


DEFAULT_LENGTHS = (4096, 8192, 16384, 32768, 65536, 131072, 262144)
DEFAULT_TASKS = (
    "niah_single_1",
    "niah_single_2",
    "niah_single_3",
    "niah_multikey_1",
    "niah_multikey_2",
    "niah_multikey_3",
    "niah_multivalue",
    "niah_multiquery",
    "vt",
    "cwe",
    "fwe",
    "qa_1",
    "qa_2",
)
REQUIRED_SOURCE_FIELDS = {"index", "input", "outputs", "answer_prefix", "length"}


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def midpoint_positions(total: int, count: int) -> List[int]:
    return [math.floor((index + 0.5) * total / count) for index in range(count)]


def read_source_positions(
    path: Path, positions: List[int], max_seq_length: int
) -> Tuple[int, Dict[int, Dict[str, object]], List[str]]:
    selected: Dict[int, Dict[str, object]] = {}
    position_set = set(positions)
    problems: List[str] = []
    rows = 0
    with path.open("r", encoding="utf-8") as fin:
        for row_position, line in enumerate(fin):
            rows += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                problems.append(f"invalid JSON {path}:{row_position + 1}: {exc}")
                continue
            missing = sorted(REQUIRED_SOURCE_FIELDS - row.keys())
            if missing:
                problems.append(f"missing fields {path}:{row_position + 1}: {missing}")
            declared = row.get("length_w_model_temp", row.get("length"))
            if not isinstance(declared, int) or declared > max_seq_length:
                problems.append(
                    f"declared length {path}:{row_position + 1}: "
                    f"{declared!r} > {max_seq_length}"
                )
            if row_position in position_set:
                selected[row_position] = row
    return rows, selected, problems


def read_jsonl(path: Path) -> Tuple[List[Dict[str, object]], List[str]]:
    rows = []
    problems = []
    with path.open("r", encoding="utf-8") as fin:
        for line_no, line in enumerate(fin, start=1):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                problems.append(f"invalid JSON {path}:{line_no}: {exc}")
    return rows, problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", default="RULER/data/official")
    parser.add_argument("--subset-root", default="RULER/data/RULER_50")
    parser.add_argument("--context-lengths", default=",".join(str(x) for x in DEFAULT_LENGTHS))
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--expected-source-rows", type=int, default=500)
    parser.add_argument("--expected-subset-rows", type=int, default=50)
    args = parser.parse_args()

    source_root = Path(args.source_root)
    subset_root = Path(args.subset_root)
    lengths = [int(item) for item in parse_csv(args.context_lengths)]
    tasks = parse_csv(args.tasks)
    problems: List[str] = []

    generation_manifest_path = source_root / "official_generation_manifest.json"
    generation_limits: Dict[Tuple[str, int], int] = {}
    if not generation_manifest_path.exists():
        problems.append(f"missing generation manifest: {generation_manifest_path}")
    else:
        generation_manifest = json.loads(generation_manifest_path.read_text(encoding="utf-8"))
        if generation_manifest.get("problems"):
            problems.append(
                f"generation manifest has problems: {generation_manifest.get('problems')}"
            )
        for item in generation_manifest.get("files", []):
            key = (str(item.get("task")), int(item.get("context_length")))
            generation_limits[key] = int(
                item.get("generation_max_seq_length", item.get("context_length"))
            )

    subset_manifest_path = subset_root / "manifest.json"
    subset_manifest_entries: Dict[Tuple[str, int], Dict[str, object]] = {}
    if not subset_manifest_path.exists():
        problems.append(f"missing subset manifest: {subset_manifest_path}")
    else:
        subset_manifest = json.loads(subset_manifest_path.read_text(encoding="utf-8"))
        for item in subset_manifest.get("files", []):
            key = (str(item.get("dataset")), int(item.get("context_length")))
            subset_manifest_entries[key] = item

    validated_groups = 0
    for task in tasks:
        for length in lengths:
            key = (task, length)
            source_path = source_root / task / f"{length}.jsonl"
            subset_path = subset_root / task / f"{length}.jsonl"
            if not source_path.exists():
                problems.append(f"missing source: {source_path}")
                continue
            if not subset_path.exists():
                problems.append(f"missing subset: {subset_path}")
                continue
            if key not in generation_limits:
                problems.append(f"missing generation manifest entry: {task}/{length}")
                continue
            positions = midpoint_positions(
                args.expected_source_rows, args.expected_subset_rows
            )
            source_rows, selected, source_problems = read_source_positions(
                source_path, positions, generation_limits[key]
            )
            problems.extend(source_problems)
            if source_rows != args.expected_source_rows:
                problems.append(
                    f"source rows {source_path}: {source_rows} != {args.expected_source_rows}"
                )
                continue
            subset_rows, subset_problems = read_jsonl(subset_path)
            problems.extend(subset_problems)
            if len(subset_rows) != args.expected_subset_rows:
                problems.append(
                    f"subset rows {subset_path}: {len(subset_rows)} != "
                    f"{args.expected_subset_rows}"
                )
                continue
            for subset_position, (source_position, subset_row) in enumerate(
                zip(positions, subset_rows)
            ):
                expected = {"task": task, **selected[source_position]}
                if subset_row != expected:
                    problems.append(
                        f"subset mismatch {subset_path}:{subset_position + 1} "
                        f"source_position={source_position}"
                    )
                    break
            manifest_entry = subset_manifest_entries.get(key)
            if manifest_entry is None:
                problems.append(f"missing subset manifest entry: {task}/{length}")
            elif manifest_entry.get("source_positions") != positions:
                problems.append(f"subset manifest positions mismatch: {task}/{length}")
            validated_groups += 1

    expected_groups = len(tasks) * len(lengths)
    if validated_groups != expected_groups:
        problems.append(f"validated groups {validated_groups} != {expected_groups}")
    print(
        json.dumps(
            {
                "tasks": len(tasks),
                "context_lengths": lengths,
                "groups": validated_groups,
                "source_rows": validated_groups * args.expected_source_rows,
                "subset_rows": validated_groups * args.expected_subset_rows,
                "problems": problems,
            },
            indent=2,
        )
    )
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
