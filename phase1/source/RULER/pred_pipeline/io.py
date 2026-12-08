"""Method-agnostic RULER data and result JSONL helpers."""

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

from RULER.pred_pipeline.official_settings import RULER_MAX_NEW_TOKENS


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def ruler_data_path(
    data_root: Path,
    data_layout: str,
    context_length: int,
    dataset: str,
) -> Path:
    if data_layout == "task_first":
        return data_root / dataset / f"{context_length}.jsonl"
    return data_root / str(context_length) / f"{dataset}.jsonl"


def parse_int_map(value: str) -> Dict[str, int]:
    merged = dict(RULER_MAX_NEW_TOKENS)
    if not value:
        return merged
    for item in parse_csv(value):
        key, sep, raw = item.partition(":")
        if not sep:
            raise ValueError(f"Invalid max-new-tokens-map entry: {item!r}")
        merged[key.strip()] = int(raw.strip())
    return merged


def selected_positions(total: int, count: int, selection: str) -> List[int]:
    if count <= 0 or count >= total:
        return list(range(total))
    if selection == "first":
        return list(range(count))
    return [math.floor((i + 0.5) * total / count) for i in range(count)]


def read_jsonl(path: Path, max_examples: int = 0, sample_selection: str = "first") -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    with path.open("r", encoding="utf-8") as fin:
        for line in fin:
            rows.append(json.loads(line))
            if max_examples and sample_selection == "first" and len(rows) >= max_examples:
                break
    if max_examples and sample_selection != "first":
        positions = selected_positions(len(rows), max_examples, sample_selection)
        rows = [rows[position] for position in positions]
    return rows


def read_jsonl_with_positions(
    path: Path,
    max_examples: int = 0,
    sample_selection: str = "first",
) -> List[Tuple[int, Dict[str, object]]]:
    """Read selected rows while retaining their positions in this JSONL file."""
    rows = read_jsonl(path)
    positions = selected_positions(len(rows), max_examples, sample_selection)
    return [(position, rows[position]) for position in positions]


def make_record_uid(
    dataset: str,
    context_length: int,
    source_row_position: int,
    source_index: object,
) -> str:
    """Build a stable result identity without assuming source index uniqueness."""
    return f"{dataset}:{context_length}:{source_row_position}:{source_index}"


def preflight_positioned_rows(
    dataset: str,
    context_length: int,
    rows: List[Tuple[int, Dict[str, object]]],
) -> Dict[str, object]:
    """Validate stable source identity before inference, including duplicate indices."""
    if not rows:
        raise ValueError(f"{dataset}/{context_length}: no source rows selected")
    positions: List[int] = []
    indices: List[object] = []
    uids: List[str] = []
    for source_row_position, row in rows:
        if not isinstance(source_row_position, int) or source_row_position < 0:
            raise ValueError(
                f"{dataset}/{context_length}: invalid source position {source_row_position!r}"
            )
        if "index" not in row:
            raise ValueError(
                f"{dataset}/{context_length}/{source_row_position}: missing source index"
            )
        if "input" not in row or not isinstance(row.get("input"), str):
            raise ValueError(
                f"{dataset}/{context_length}/{source_row_position}: missing string input"
            )
        if "outputs" not in row or not isinstance(row.get("outputs"), list):
            raise ValueError(
                f"{dataset}/{context_length}/{source_row_position}: outputs must be a list"
            )
        index = row["index"]
        positions.append(source_row_position)
        indices.append(index)
        uids.append(make_record_uid(dataset, context_length, source_row_position, index))
    if len(set(positions)) != len(positions):
        raise ValueError(f"{dataset}/{context_length}: duplicate source_row_position")
    if positions != sorted(positions):
        raise ValueError(f"{dataset}/{context_length}: selected rows are not in source order")
    if len(set(uids)) != len(uids):
        raise ValueError(f"{dataset}/{context_length}: duplicate record_uid")
    index_counts: Dict[str, int] = {}
    for index in indices:
        key = str(index)
        index_counts[key] = index_counts.get(key, 0) + 1
    duplicate_indices = {key: count for key, count in index_counts.items() if count > 1}
    return {
        "identity_schema": "ruler_record_identity_v1",
        "dataset": dataset,
        "context_length": context_length,
        "selected_rows": len(rows),
        "unique_source_positions": len(set(positions)),
        "unique_record_uids": len(set(uids)),
        "source_indices_unique": not duplicate_indices,
        "duplicate_source_indices": duplicate_indices,
        "safe_without_backfill": True,
    }


def completed_record_identities(
    records: List[Dict[str, object]],
) -> Tuple[set[str], set[str]]:
    """Return new UIDs and legacy case names for backward-compatible resume."""
    completed_uids = {
        str(record["record_uid"])
        for record in records
        if record.get("status") == "ok" and record.get("record_uid") is not None
    }
    legacy_case_names = {
        str(record.get("case_name"))
        for record in records
        if record.get("status") == "ok" and record.get("record_uid") is None
    }
    return completed_uids, legacy_case_names


def is_completed_record(
    *,
    record_uid: str,
    legacy_case_name: str,
    completed_uids: set[str],
    legacy_case_names: set[str],
) -> bool:
    return record_uid in completed_uids or legacy_case_name in legacy_case_names


def read_existing_records(path: Path) -> List[Dict[str, object]]:
    if not path.exists():
        return []
    records: List[Dict[str, object]] = []
    with path.open("r", encoding="utf-8") as fin:
        for line in fin:
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records
