"""Shared experiment runner parameterized by one explicit oracle mechanism."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import torch

from RULER.pred_pipeline.inference import (
    DEFAULT_MODEL_NAME,
    append_jsonl,
    build_ruler_prompt,
    default_run_id,
    load_model,
    load_tokenizer,
    parse_context_lengths,
    set_seed,
    utc_timestamp,
)
from RULER.pred_pipeline.io import (
    make_record_uid,
    parse_csv,
    parse_int_map,
    preflight_positioned_rows,
    read_jsonl_with_positions,
    ruler_data_path,
)
from RULER.pred_pipeline.scoring import ruler_score, summarize_ruler

from .evidence import SUPPORTED_TASKS, build_evidence_bundle, build_gold_token_selection
from .protocol import OracleMechanism


DEFAULT_FULLKV_REFERENCE = Path(
    "fullkv/ruler_results/pred/qwen3_fullkv_promptfix_h100_20260715T070124Z"
)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _row_sha256(row: Dict[str, Any]) -> str:
    canonical = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256(canonical)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def task_run_dir(output_dir: Path, task: str, run_id: str) -> Path:
    """Return the canonical task-first ownership root for one run."""
    return output_dir / task / run_id


def cell_dir(output_dir: Path, task: str, run_id: str, length: int) -> Path:
    """Return one context-length cell below its task-owned run."""
    return task_run_dir(output_dir, task, run_id) / str(length)


def _fullkv_by_uid(reference_root: Optional[Path], task: str, length: int) -> Dict[str, Dict[str, Any]]:
    if reference_root is None:
        return {}
    path = reference_root / task / str(length) / "FullKV.jsonl"
    records = _read_jsonl(path)
    return {str(row["record_uid"]): row for row in records if row.get("record_uid")}


def _answer_lengths(tokenizer: Any, answers: Iterable[str]) -> List[int]:
    return [
        len(tokenizer(str(answer), add_special_tokens=False)["input_ids"])
        for answer in answers
    ]


def build_parser(mechanism_name: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path", default=os.environ.get("MODEL_PATH", DEFAULT_MODEL_NAME))
    parser.add_argument("--data-root", type=Path, default=Path("RULER/data/RULER_50"))
    parser.add_argument("--data-layout", choices=("task_first", "length_first"), default="task_first")
    parser.add_argument("--qa-source-root", type=Path, default=Path("RULER/data/qa_sources"))
    parser.add_argument("--datasets", default=",".join(SUPPORTED_TASKS))
    parser.add_argument("--context-lengths", default="65536,131072")
    parser.add_argument("--max-examples", type=int, default=0)
    parser.add_argument(
        "--sample-selection",
        choices=("first", "stratified_midpoint"),
        default="first",
    )
    parser.add_argument("--max-new-tokens-map", default="")
    parser.add_argument("--prompt-mode", default="chat_with_answer_prefix")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=(
            Path("context_routing/oracle_ceiling") / mechanism_name / "results"
        ),
    )
    parser.add_argument("--run-id", default="")
    parser.add_argument("--fullkv-reference-dir", type=Path, default=DEFAULT_FULLKV_REFERENCE)
    parser.add_argument("--no-fullkv-reference", action="store_true")
    parser.add_argument("--resume-skip-existing", action="store_true")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--torch-dtype", default="bfloat16")
    parser.add_argument("--device-map", default="auto")
    parser.add_argument("--attn-implementation", default="sdpa")
    parser.add_argument("--trust-remote-code", action="store_true")
    return parser


def _run_cell(
    *,
    args: argparse.Namespace,
    task: str,
    length: int,
    mechanism: OracleMechanism,
    model: torch.nn.Module,
    tokenizer: Any,
    run_id: str,
    max_new_tokens: int,
) -> Dict[str, Any]:
    source_path = ruler_data_path(args.data_root, args.data_layout, length, task)
    rows = read_jsonl_with_positions(source_path, args.max_examples, args.sample_selection)
    identity_audit = preflight_positioned_rows(task, length, rows)
    reference_root = None if args.no_fullkv_reference else args.fullkv_reference_dir
    fullkv = _fullkv_by_uid(reference_root, task, length)
    result_dir = cell_dir(args.output_dir, task, run_id, length)
    result_path = result_dir / f"{mechanism.name}.jsonl"
    if result_path.exists() and not args.resume_skip_existing:
        raise FileExistsError(
            f"refusing to append duplicate records to {result_path}; "
            "use --resume-skip-existing or a new run id"
        )
    existing = _read_jsonl(result_path) if args.resume_skip_existing else []
    completed = {
        str(row["record_uid"])
        for row in existing
        if row.get("status") in {"ok", "invalid_gold"} and row.get("record_uid")
    }
    if reference_root is not None:
        expected_uids = {
            make_record_uid(task, length, position, row.get("index"))
            for position, row in rows
        }
        missing_reference = sorted(expected_uids - set(fullkv))
        if missing_reference:
            raise ValueError(
                f"FullKV reference is missing {len(missing_reference)} selected identities "
                f"for {task}/{length}; first missing={missing_reference[0]}"
            )

    for source_position, source_row in rows:
        row = dict(source_row)
        uid = make_record_uid(task, length, source_position, row.get("index"))
        if uid in completed:
            continue
        started = time.perf_counter()
        base: Dict[str, Any] = {
            "timestamp_utc": utc_timestamp(),
            "run_id": run_id,
            "result_layout": "task_first_v1",
            "benchmark_name": "RULER",
            "subset": task,
            "context_length_target": length,
            "source_row_position": source_position,
            "index": row.get("index"),
            "record_uid": uid,
            "source_row_sha256": _row_sha256(row),
            "method": mechanism.name,
            "evidence_policy": None,
            "oracle_contract": "oracle_result_v1",
            "mechanism_contract": mechanism.contract_version,
            "answers": [str(value) for value in row.get("outputs", [])],
            "max_new_tokens": max_new_tokens,
        }
        try:
            bundle = build_evidence_bundle(task, row, args.qa_source_root)
            base["evidence_policy"] = bundle.evidence_policy
            full_prompt, full_prompt_meta = build_ruler_prompt(tokenizer, row, args.prompt_mode)
            full_ids = tokenizer(full_prompt, add_special_tokens=False)["input_ids"]
            reference = fullkv.get(uid)
            base.update(
                {
                    "gold_audit": bundle.audit,
                    "full_prompt_tokens": len(full_ids),
                    "full_prompt_sha256": _sha256(full_prompt),
                    "answer_token_lengths": _answer_lengths(tokenizer, base["answers"]),
                    "answer_length_warning": any(
                        length_value >= max_new_tokens for length_value in _answer_lengths(tokenizer, base["answers"])
                    ),
                    "fullkv_reference_found": reference is not None,
                    "fullkv_pred": reference.get("pred") if reference else None,
                    "fullkv_score": reference.get("score") if reference else None,
                    **full_prompt_meta,
                }
            )
            if not bundle.structurally_valid:
                base.update(
                    {
                        "status": "invalid_gold",
                        "pred": "",
                        "score": None,
                        "manual_review_reasons": ["structural_gold_audit_failed"],
                    }
                )
                append_jsonl(result_path, base)
                continue

            mechanism_result = mechanism.generate(
                model=model,
                tokenizer=tokenizer,
                row=row,
                bundle=bundle,
                selection=build_gold_token_selection(tokenizer, full_prompt, bundle),
                full_prompt=full_prompt,
                prompt_mode=args.prompt_mode,
                max_new_tokens=max_new_tokens,
            )
            pred = mechanism_result.pred
            metrics = mechanism_result.metrics
            base.update(mechanism_result.provenance)
            score = ruler_score(pred, base["answers"], task)
            reasons: List[str] = []
            if score < 100.0:
                reasons.append("oracle_score_below_100")
            if int(metrics.get("output_tokens", 0)) >= max_new_tokens:
                reasons.append("generation_hit_max_new_tokens")
            if (
                bundle.audit.get("answer_string_coverage_applicable", True)
                and not bundle.audit.get("answer_string_covered", True)
            ):
                reasons.append("answer_string_not_found_in_gold_docs")
            base.update(
                {
                    "status": "ok",
                    "pred": pred,
                    "score": score,
                    "score_delta_vs_fullkv": (
                        round(score - float(base["fullkv_score"]), 4)
                        if base.get("fullkv_score") is not None
                        else None
                    ),
                    "manual_review_reasons": reasons,
                    **metrics,
                }
            )
        except Exception as exc:
            mechanism.reset_after_error()
            base.update(
                {
                    "status": "error",
                    "pred": "",
                    "score": None,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
        base["case_latency_sec"] = round(time.perf_counter() - started, 6)
        append_jsonl(result_path, base)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    records = _read_jsonl(result_path)
    summary = summarize_ruler(records, task)
    ok = [row for row in records if row.get("status") == "ok"]
    manual_review_reason_counts = Counter(
        str(reason)
        for row in ok
        for reason in (row.get("manual_review_reasons") or [])
    )
    gold_warning_counts = Counter(
        str(warning)
        for row in records
        for warning in ((row.get("gold_audit") or {}).get("warnings") or [])
    )
    semantic_label_status_counts = Counter(
        str((row.get("gold_audit") or {}).get("semantic_label_status") or "missing")
        for row in records
    )
    summary.update(
        {
            "run_id": run_id,
            "result_layout": "task_first_v1",
            "method": mechanism.name,
            "task": task,
            "context_length": length,
            "result_path": str(result_path),
            "num_invalid_gold": sum(row.get("status") == "invalid_gold" for row in records),
            "num_errors": sum(row.get("status") == "error" for row in records),
            "num_manual_review": sum(bool(row.get("manual_review_reasons")) for row in ok),
            "manual_review_reason_counts": dict(sorted(manual_review_reason_counts.items())),
            "gold_warning_counts": dict(sorted(gold_warning_counts.items())),
            "semantic_label_status_counts": dict(sorted(semantic_label_status_counts.items())),
            "mean_score_delta_vs_fullkv": (
                round(sum(float(row["score_delta_vs_fullkv"]) for row in ok if row.get("score_delta_vs_fullkv") is not None) /
                      sum(row.get("score_delta_vs_fullkv") is not None for row in ok), 4)
                if any(row.get("score_delta_vs_fullkv") is not None for row in ok)
                else None
            ),
            "identity_audit": identity_audit,
        }
    )
    _write_json(result_dir / f"{mechanism.name}.summary.json", summary)
    return summary


def main(mechanism: OracleMechanism, argv: Optional[List[str]] = None) -> None:
    args = build_parser(mechanism.name).parse_args(argv)
    tasks = parse_csv(args.datasets)
    unknown_tasks = sorted(set(tasks) - set(SUPPORTED_TASKS))
    if unknown_tasks:
        raise SystemExit(f"active oracle supports only: {', '.join(SUPPORTED_TASKS)}")
    lengths = parse_context_lengths(args.context_lengths)
    max_tokens = parse_int_map(args.max_new_tokens_map)
    run_id = args.run_id or default_run_id(mechanism.name)
    set_seed(args.seed)

    tokenizer = load_tokenizer(args.model_path, args.trust_remote_code)
    model = load_model(
        args.model_path,
        args.torch_dtype,
        args.device_map,
        args.attn_implementation,
        args.trust_remote_code,
    )
    mechanism.setup(model)
    base_config = {
        "timestamp_utc": utc_timestamp(),
        "run_id": run_id,
        "result_layout": "task_first_v1",
        "oracle_contract": "oracle_result_v1",
        "mechanism": mechanism.name,
        "mechanism_contract": mechanism.contract_version,
        "mechanism_protocol": mechanism.protocol_metadata,
        "context_lengths": lengths,
        "model_path": args.model_path,
        "prompt_mode": args.prompt_mode,
        "data_root": str(args.data_root),
        "qa_source_root": str(args.qa_source_root),
        "fullkv_reference_dir": None if args.no_fullkv_reference else str(args.fullkv_reference_dir),
    }
    for task in tasks:
        config = {**base_config, "task": task}
        run_dir = task_run_dir(args.output_dir, task, run_id)
        _write_json(run_dir / "run_config.json", config)
        summaries = []
        for length in lengths:
            summaries.append(
                _run_cell(
                    args=args,
                    task=task,
                    length=length,
                    mechanism=mechanism,
                    model=model,
                    tokenizer=tokenizer,
                    run_id=run_id,
                    max_new_tokens=max_tokens[task],
                )
            )
        _write_json(run_dir / "run_summary.json", {"config": config, "cells": summaries})
