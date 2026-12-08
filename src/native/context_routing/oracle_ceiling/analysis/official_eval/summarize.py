#!/usr/bin/env python3
"""Validate and summarize one FullKV-plus-oracle comparison panel."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def summarize_cell(rows: Iterable[Dict[str, Any]], expected_rows: int) -> Dict[str, Any]:
    records = list(rows)
    if len(records) != expected_rows:
        raise ValueError(f"expected {expected_rows} rows, found {len(records)}")
    uids = [str(row.get("record_uid") or "") for row in records]
    if any(not uid for uid in uids) or len(set(uids)) != len(uids):
        raise ValueError("cell has missing or duplicate record_uid")
    statuses = Counter(str(row.get("status")) for row in records)
    if statuses != {"ok": expected_rows}:
        raise ValueError(f"cell statuses are not all ok: {dict(statuses)}")
    reasons = Counter(
        str(reason)
        for row in records
        for reason in (row.get("manual_review_reasons") or [])
    )
    warnings = Counter(
        str(warning)
        for row in records
        for warning in ((row.get("gold_audit") or {}).get("warnings") or [])
    )
    semantic_statuses = Counter(
        str((row.get("gold_audit") or {}).get("semantic_label_status") or "missing")
        for row in records
    )
    return {
        "rows": len(records),
        "unique_record_uids": len(set(uids)),
        "status_counts": dict(sorted(statuses.items())),
        "manual_review_reason_counts": dict(sorted(reasons.items())),
        "gold_warning_counts": dict(sorted(warnings.items())),
        "semantic_label_status_counts": dict(sorted(semantic_statuses.items())),
    }


def compare_matched_records(
    left_records: Iterable[Dict[str, Any]],
    right_records: Iterable[Dict[str, Any]],
    selection_field: str,
) -> Dict[str, Any]:
    """Compare two arms that must share record identity and token selection."""
    left = {str(row.get("record_uid") or ""): row for row in left_records}
    right = {str(row.get("record_uid") or ""): row for row in right_records}
    if "" in left or "" in right:
        raise ValueError("matched comparison has missing record_uid")
    if set(left) != set(right):
        raise ValueError("matched record_uid sets differ")
    mismatches = [
        uid
        for uid in sorted(left)
        if left[uid].get(selection_field) != right[uid].get(selection_field)
    ]
    transitions = Counter()
    deltas = []
    for uid in sorted(left):
        left_score = float(left[uid]["score"])
        right_score = float(right[uid]["score"])
        left_exact = left_score == 100.0
        right_exact = right_score == 100.0
        if left_exact and right_exact:
            transitions["both_exact"] += 1
        elif left_exact:
            transitions["left_only_exact"] += 1
        elif right_exact:
            transitions["right_only_exact"] += 1
        else:
            transitions["neither_exact"] += 1
        deltas.append(right_score - left_score)
    return {
        "rows": len(left),
        "selection_field": selection_field,
        "selection_mismatches": mismatches,
        "selection_identical": not mismatches,
        "mean_runner_score_right_minus_left": round(sum(deltas) / len(deltas), 4)
        if deltas
        else 0.0,
        "exact_match_transitions": {
            key: transitions.get(key, 0)
            for key in (
                "both_exact",
                "left_only_exact",
                "right_only_exact",
                "neither_exact",
            )
        },
    }


def load_fullkv_scores(path: Path) -> Dict[tuple[str, int], float]:
    scores: Dict[tuple[str, int], float] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("baseline") != "fullkv":
                continue
            scores[(str(row["task"]), int(row["context_length"]))] = float(row["score"])
    return scores


def render_markdown(payload: Dict[str, Any]) -> str:
    mechanisms = payload["mechanisms"]
    headers = ["Task", "Length", "FullKV"] + [item["label"] for item in mechanisms]
    lines = [
        f"# Oracle comparison: {payload['panel_id']}",
        "",
        "All oracle values below come from NVIDIA/RULER official evaluation.",
        "FullKV uses the pinned official by-task-length summary.",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] + ["---:"] * (len(headers) - 1)) + "|",
    ]
    for cell in payload["score_table"]:
        values = [cell["task"], str(cell["context_length"]), f"{cell['FullKV']:.1f}"]
        values.extend(f"{cell[item['name']]:.1f}" for item in mechanisms)
        lines.append("| " + " | ".join(values) + " |")

    lines.extend(
        [
            "",
            "## Recorded caveats",
            "",
            "| Mechanism | Task | Length | Below 100 | Hit generation limit | Gold warnings |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for item in payload["cell_audits"]:
        reasons = item["audit"]["manual_review_reason_counts"]
        warnings = sum(item["audit"]["gold_warning_counts"].values())
        lines.append(
            "| {mechanism} | {task} | {length} | {below} | {limit} | {warnings} |".format(
                mechanism=item["mechanism"],
                task=item["task"],
                length=item["context_length"],
                below=reasons.get("oracle_score_below_100", 0),
                limit=reasons.get("generation_hit_max_new_tokens", 0),
                warnings=warnings,
            )
        )
    lines.extend(
        [
            "",
            "## Matched mask–reprefill comparison",
            "",
            "| Task | Length | Selection mismatches | Official delta | Mask only exact | Reprefill only exact |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for item in payload["matched_comparison"]["cells"]:
        transitions = item["exact_match_transitions"]
        lines.append(
            "| {task} | {length} | {mismatches} | {delta:.1f} | {left_only} | {right_only} |".format(
                task=item["task"],
                length=item["context_length"],
                mismatches=len(item["selection_mismatches"]),
                delta=item["official_score_right_minus_left"],
                left_only=transitions["left_only_exact"],
                right_only=transitions["right_only_exact"],
            )
        )
    lines.extend(
        [
            "",
            "`gold_warning_counts=0` proves structural/source checks passed; it does not",
            "prove semantic gold-document correctness. See",
            "`analysis/gold_evidence/semantic_labels/README.md`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    tasks = [str(task) for task in manifest["tasks"]]
    lengths = [int(length) for length in manifest["context_lengths"]]
    expected_rows = int(manifest["expected_rows_per_cell"])
    fullkv_scores = load_fullkv_scores(
        Path(manifest["fullkv"]["official_by_task_length_csv"])
    )
    mechanisms = manifest["mechanisms"]

    official: Dict[str, Dict[tuple[str, int], float]] = {}
    cell_audits = []
    rows_by_mechanism_cell: Dict[tuple[str, str, int], List[Dict[str, Any]]] = {}
    for mechanism in mechanisms:
        name = str(mechanism["name"])
        official[name] = {}
        for length in lengths:
            official_path = Path(mechanism["official_eval_root"]) / str(length) / "official_scores.json"
            official_payload = json.loads(official_path.read_text(encoding="utf-8"))
            for task in tasks:
                score = official_payload["scores"][task]
                if score.get("nulls") != f"0/{expected_rows}":
                    raise ValueError(f"{name}/{task}/{length}: official nulls={score.get('nulls')}")
                official[name][(task, length)] = float(score["score"])

                result_path = (
                    Path(mechanism["results_root"])
                    / task
                    / str(mechanism["run_id"])
                    / str(length)
                    / f"{name}.jsonl"
                )
                records = read_jsonl(result_path)
                rows_by_mechanism_cell[(name, task, length)] = records
                cell_audits.append(
                    {
                        "mechanism": name,
                        "task": task,
                        "context_length": length,
                        "result_path": str(result_path),
                        "official_score": official[name][(task, length)],
                        "audit": summarize_cell(records, expected_rows),
                    }
                )

    score_table = []
    for task in tasks:
        for length in lengths:
            key = (task, length)
            if key not in fullkv_scores:
                raise ValueError(f"missing FullKV official score for {task}/{length}")
            cell = {"task": task, "context_length": length, "FullKV": fullkv_scores[key]}
            cell.update({name: scores[key] for name, scores in official.items()})
            score_table.append(cell)

    matched = manifest["matched_comparison"]
    left = str(matched["left"])
    right = str(matched["right"])
    selection_field = str(matched["required_selection_field"])
    matched_cells = []
    for task in tasks:
        for length in lengths:
            comparison = compare_matched_records(
                rows_by_mechanism_cell[(left, task, length)],
                rows_by_mechanism_cell[(right, task, length)],
                selection_field,
            )
            comparison.update(
                {
                    "task": task,
                    "context_length": length,
                    "official_score_right_minus_left": round(
                        official[right][(task, length)] - official[left][(task, length)], 4
                    ),
                }
            )
            matched_cells.append(comparison)

    payload = {
        "panel_id": manifest["panel_id"],
        "manifest": str(args.manifest),
        "mechanisms": [
            {"name": item["name"], "label": item["label"], "run_id": item["run_id"]}
            for item in mechanisms
        ],
        "score_table": score_table,
        "cell_audits": cell_audits,
        "matched_comparison": {"left": left, "right": right, "cells": matched_cells},
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "summary.json"
    markdown_path = args.output_dir / "summary.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(payload), encoding="utf-8")
    print(json_path)
    print(markdown_path)


if __name__ == "__main__":
    main()
