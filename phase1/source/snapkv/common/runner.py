#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from RULER.pred_pipeline.inference import (
    DEFAULT_MODEL_NAME, append_jsonl, build_ruler_prompt, config_summary,
    default_run_id, load_model, load_tokenizer, parse_context_lengths,
    parse_csv, set_seed, utc_timestamp,
)
from RULER.pred_pipeline.io import (
    completed_record_identities, is_completed_record, make_record_uid,
    parse_int_map, preflight_positioned_rows, read_existing_records, read_jsonl_with_positions,
    ruler_data_path,
)
from RULER.pred_pipeline.official_settings import RULER_DATASETS, RULER_MAX_NEW_TOKENS
from RULER.pred_pipeline.scoring import ruler_score, summarize_ruler
from snapkv.common.generation import run_snapkv_case
from snapkv.common.policy import resolve_snapkv_plan


def parse_args(*, default_output_dir: str) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="SnapKV PyTorch simulation on RULER")
    p.add_argument("--model-path", default=DEFAULT_MODEL_NAME)
    p.add_argument("--data-root", default="RULER/data/RULER_50")
    p.add_argument("--data-layout", default="task_first", choices=["task_first", "length_first"])
    p.add_argument("--output-dir", default=default_output_dir)
    p.add_argument("--run-id")
    p.add_argument("--context-lengths", default="4096")
    p.add_argument("--datasets", default=",".join(RULER_DATASETS))
    p.add_argument("--max-examples", type=int, default=0)
    p.add_argument("--sample-start", type=int, default=0)
    p.add_argument("--sample-end", type=int)
    p.add_argument("--sample-selection", choices=["first", "stratified_midpoint"], default="first")
    p.add_argument("--max-new-tokens", type=int, default=128)
    p.add_argument("--max-new-tokens-map", default="default:128,vt:30,cwe:120,fwe:50,qa_1:32,qa_2:32")
    p.add_argument("--prompt-mode", default="chat_with_answer_prefix", choices=["chat_with_answer_prefix"])
    p.add_argument("--torch-dtype", default="bfloat16")
    p.add_argument("--device-map", default="auto")
    p.add_argument("--attn-implementation", default="sdpa", choices=["auto", "sdpa", "eager"])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--trust-remote-code", action="store_true")
    p.add_argument("--resume-skip-existing", action="store_true")
    p.add_argument("--require-all-data-files", action="store_true")
    p.add_argument(
        "--allow-protocol-overrides", action="store_true",
        help="Disable strict shared RULER protocol checks; never use for formal runs.",
    )
    p.add_argument("--window-size", type=int, default=32)
    p.add_argument("--kernel-size", type=int, default=5)
    p.add_argument("--pooling", choices=["avgpool", "maxpool"], default="avgpool")
    budget = p.add_mutually_exclusive_group(required=True)
    budget.add_argument("--token-budget", type=int)
    budget.add_argument("--retention-ratio", type=float)
    return p.parse_args()


def run(
    *, default_output_dir: str, variant_name: str, required_token_budget: int,
    required_window_size: int, required_kernel_size: int, required_pooling: str,
) -> None:
    args = parse_args(default_output_dir=default_output_dir)
    requirements = {
        "token budget": (args.token_budget, required_token_budget),
        "window size": (args.window_size, required_window_size),
        "kernel size": (args.kernel_size, required_kernel_size),
        "pooling": (args.pooling, required_pooling),
    }
    mismatches = [
        f"{name}={actual!r}, expected {expected!r}"
        for name, (actual, expected) in requirements.items()
        if actual != expected
    ]
    if args.retention_ratio is not None:
        mismatches.append("retention ratio is not allowed")
    if mismatches:
        raise ValueError(f"{variant_name} configuration mismatch: " + "; ".join(mismatches))
    if args.sample_start < 0 or (args.sample_end is not None and args.sample_end <= args.sample_start):
        raise ValueError("invalid sample range")
    set_seed(args.seed)
    run_id = args.run_id or default_run_id("qwen3_snapkv_sim_ruler")
    output_dir, data_root = Path(args.output_dir), Path(args.data_root)
    lengths, datasets = parse_context_lengths(args.context_lengths), parse_csv(args.datasets)
    generation_budgets = parse_int_map(args.max_new_tokens_map)
    if not args.allow_protocol_overrides:
        expected_lengths = {4096, 8192, 16384, 32768, 65536, 131072}
        violations = []
        if args.data_layout != "task_first": violations.append("data_layout must be task_first")
        if args.prompt_mode != "chat_with_answer_prefix": violations.append("prompt_mode mismatch")
        if args.torch_dtype != "bfloat16": violations.append("torch_dtype must be bfloat16")
        if args.attn_implementation != "sdpa": violations.append("attention must be sdpa")
        if args.seed != 42: violations.append("seed must be 42")
        if not set(lengths).issubset(expected_lengths): violations.append("non-canonical context length")
        unknown = sorted(set(datasets) - set(RULER_DATASETS))
        if unknown: violations.append(f"unknown datasets: {unknown}")
        for dataset in datasets:
            expected = RULER_MAX_NEW_TOKENS.get(dataset, RULER_MAX_NEW_TOKENS["default"])
            actual = generation_budgets.get(dataset, generation_budgets["default"])
            if actual != expected:
                violations.append(f"{dataset} max_new_tokens={actual}, expected {expected}")
        if violations:
            raise ValueError("Strict RULER protocol preflight failed: " + "; ".join(violations))
    missing = [ruler_data_path(data_root, args.data_layout, length, dataset)
               for dataset in datasets for length in lengths
               if not ruler_data_path(data_root, args.data_layout, length, dataset).exists()]
    if missing and args.require_all_data_files:
        raise FileNotFoundError("Requested RULER files missing:\n" + "\n".join(map(str, missing)))
    positioned_by_group = {}
    identity_preflight = []
    for dataset in datasets:
        for length in lengths:
            path = ruler_data_path(data_root, args.data_layout, length, dataset)
            if not path.exists():
                continue
            all_positioned = read_jsonl_with_positions(path)
            full_report = preflight_positioned_rows(dataset, length, all_positioned)
            selected = read_jsonl_with_positions(path, args.max_examples, args.sample_selection)
            selected = selected[args.sample_start:args.sample_end]
            selected_report = preflight_positioned_rows(dataset, length, selected)
            full_report["selected_preflight"] = selected_report
            identity_preflight.append(full_report)
            positioned_by_group[(dataset, length)] = selected
            print("[SnapKV identity preflight] " + json.dumps(full_report, ensure_ascii=False))
    tokenizer = load_tokenizer(args.model_path, trust_remote_code=args.trust_remote_code)
    model = load_model(args.model_path, args.torch_dtype, args.device_map,
                       args.attn_implementation, args.trust_remote_code)
    cfg = config_summary(model, args.model_path, args.torch_dtype)
    cfg.update(vars(args))
    cfg["max_new_tokens_resolved_map"] = generation_budgets
    cfg["strict_ruler_protocol"] = not args.allow_protocol_overrides
    cfg["record_identity_schema"] = "ruler_record_identity_v1"
    cfg["identity_assigned_before_prediction"] = True
    cfg["identity_preflight"] = identity_preflight
    cfg["snapkv_workspace_variant"] = variant_name
    cfg.update({"method": "SnapKVSimulation",
                "official_reference_revision": "e216ddc84c5bd210378cbdbbba12ba02102aa640",
                "kernel_speedup_claimable": False})
    append_jsonl(output_dir / f"{run_id}.config.jsonl", cfg)
    for dataset in datasets:
        for length in lengths:
            path = ruler_data_path(data_root, args.data_layout, length, dataset)
            if not path.exists():
                continue
            rows = positioned_by_group[(dataset, length)]
            result_dir = output_dir / run_id / dataset / str(length)
            jsonl_path = result_dir / "SnapKVSimulation.jsonl"
            records = read_existing_records(jsonl_path)
            completed_uids, legacy_names = completed_record_identities(records)
            legacy_ok = [record for record in records
                         if record.get("status") == "ok" and record.get("record_uid") is None]
            if legacy_ok:
                raise ValueError(
                    f"{dataset}/{length}: refusing unsafe resume from {len(legacy_ok)} legacy "
                    "records without record_uid; use a new run_id"
                )
            attempted, started = 0, time.perf_counter()
            for source_row_position, row in rows:
                index = row.get("index", source_row_position)
                case = f"{dataset}_{length}_row{source_row_position}_{index}"
                record_uid = make_record_uid(dataset, length, source_row_position, index)
                if args.resume_skip_existing and is_completed_record(
                    record_uid=record_uid, legacy_case_name=case,
                    completed_uids=completed_uids, legacy_case_names=legacy_names,
                ):
                    continue
                attempted += 1
                prompt, metadata = build_ruler_prompt(tokenizer, row, args.prompt_mode)
                encoded = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
                try:
                    plan = resolve_snapkv_plan(
                        int(encoded["input_ids"].shape[-1]), window_size=args.window_size,
                        kernel_size=args.kernel_size, pooling=args.pooling,
                        token_budget=args.token_budget, retention_ratio=args.retention_ratio,
                    )
                    record = run_snapkv_case(
                        model=model, tokenizer=tokenizer, encoded=encoded, prompt_text=prompt,
                        plan=plan, output_dir=result_dir, run_id=run_id, case_name=case,
                        model_name=args.model_path, torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        max_new_tokens=generation_budgets.get(
                            dataset, generation_budgets.get("default", args.max_new_tokens)),
                        subset=dataset, context_length_target=length,
                        extra_fields={"index": index, "source_row_position": source_row_position,
                                      "record_uid": record_uid,
                                      "snapkv_workspace_variant": variant_name,
                                      "answers": row.get("outputs", []),
                                      "ruler_declared_length": row.get("length"), **metadata},
                    )
                    record["pred"] = Path(record["generated_text_path"]).read_text(encoding="utf-8")
                    record["score"] = ruler_score(record["pred"], list(record["answers"]), dataset)
                    record["status"] = "ok"
                except (RuntimeError, ValueError, TypeError) as exc:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    record = {"timestamp_utc": utc_timestamp(), "run_id": run_id,
                              "benchmark_name": "RULER", "method": "SnapKVSimulation",
                              "subset": dataset, "case_name": case, "index": index,
                              "source_row_position": source_row_position,
                              "record_uid": record_uid,
                              "snapkv_workspace_variant": variant_name, "status": "error",
                              "error_type": type(exc).__name__, "error_message": str(exc),
                              "answers": row.get("outputs", []),
                              "ruler_declared_length": row.get("length"), **metadata}
                record.setdefault("index", index)
                record.setdefault("source_row_position", source_row_position)
                record.setdefault("record_uid", record_uid)
                record.setdefault("answers", row.get("outputs", []))
                expected_uid = make_record_uid(dataset, length, source_row_position, index)
                if record["record_uid"] != expected_uid:
                    raise RuntimeError(f"record_uid changed before write: {record['record_uid']!r}")
                if record["source_row_position"] != source_row_position or record["index"] != index:
                    raise RuntimeError("source identity changed before write")
                if list(record["answers"]) != list(row.get("outputs", [])):
                    raise RuntimeError("source answers changed before write")
                append_jsonl(jsonl_path, record)
                records.append(record)
                print(json.dumps({k: record.get(k) for k in
                                  ("case_name", "status", "score", "error_message")},
                                 ensure_ascii=False))
            summary = {
                "run_id": run_id, "benchmark_name": "RULER", "method": "SnapKVSimulation",
                "snapkv_workspace_variant": variant_name,
                "subset": dataset, "context_length_target": length,
                "num_requested": len(rows), "num_attempted_this_process": attempted,
                "dataset_wall_time_sec_this_process": round(time.perf_counter() - started, 6),
                "token_budget_requested": args.token_budget,
                "budget_mode": "fixed_token_budget" if args.token_budget is not None else "relative_retention",
                "retention_ratio_requested": args.retention_ratio,
                "window_size": args.window_size, "kernel_size": args.kernel_size,
                "pooling": args.pooling, "full_kv_retained": False,
                "generated_kv_policy": "append_without_recompression",
                "record_identity_schema": "ruler_record_identity_v1",
                "identity_assigned_before_prediction": True,
                **summarize_ruler(records, dataset),
            }
            append_jsonl(output_dir / f"{run_id}.summary.jsonl", summary)
