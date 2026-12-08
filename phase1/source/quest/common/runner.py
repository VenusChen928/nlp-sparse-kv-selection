#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quest.common.generation import run_quest_case
from quest.common.page_policy import resolve_page_plan
from RULER.pred_pipeline.inference import (
    DEFAULT_MODEL_NAME, append_jsonl, build_ruler_prompt, config_summary,
    default_run_id, load_model, load_tokenizer, parse_context_lengths,
    parse_csv, set_seed, utc_timestamp,
)
from RULER.pred_pipeline.io import (
    completed_record_identities,
    is_completed_record,
    make_record_uid,
    parse_int_map,
    preflight_positioned_rows,
    read_existing_records,
    read_jsonl_with_positions,
    ruler_data_path,
)
from RULER.pred_pipeline.official_settings import RULER_DATASETS, RULER_MAX_NEW_TOKENS
from RULER.pred_pipeline.scoring import ruler_score, summarize_ruler


def parse_args(
    *, default_output_dir: str, required_page_size: int, variant_name: str,
    required_prompt_decode_axis: str, required_question_sparse_window_tokens: int,
    required_page_estimator: str,
    required_recall_multiplier: int,
) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=f"Quest {variant_name} PyTorch simulation on RULER"
    )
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
        help="Disable strict shared RULER checks; never use for formal runs.",
    )
    p.add_argument("--page-size", type=int, default=required_page_size)
    p.add_argument("--skip-layers", type=int, default=2)
    p.add_argument("--minimum-selected-pages", type=int, default=3)
    p.add_argument("--simulation-backend", choices=["metadata_gather", "reference_mask"],
                   default="metadata_gather")
    p.add_argument(
        "--page-estimator", choices=["quest_extrema", "mean", "extrema_exact_rerank"],
        default=required_page_estimator,
    )
    p.add_argument("--recall-multiplier", type=int, default=required_recall_multiplier)
    p.add_argument(
        "--prompt-decode-axis",
        choices=["full_prefill", "question_sparse"],
        default=required_prompt_decode_axis,
    )
    p.add_argument(
        "--question-sparse-window-tokens",
        type=int,
        default=required_question_sparse_window_tokens,
    )
    budget = p.add_mutually_exclusive_group(required=True)
    budget.add_argument("--token-budget", type=int)
    budget.add_argument("--retention-ratio", type=float)
    return p.parse_args()


def run(
    *, default_output_dir: str, required_page_size: int, variant_name: str,
    required_prompt_decode_axis: str = "full_prefill",
    required_question_sparse_window_tokens: int = 0,
    required_token_budget: int = 2048,
    prompt_partition_resolver: Optional[
        Callable[..., tuple[dict[str, torch.Tensor], int, dict[str, Any]]]
    ] = None,
    prompt_partition_policy: str = "whole_prompt_once",
    prompt_partition_max_tokens: Optional[int] = None,
    required_page_estimator: str = "quest_extrema",
    required_recall_multiplier: int = 1,
) -> None:
    args = parse_args(
        default_output_dir=default_output_dir,
        required_page_size=required_page_size,
        variant_name=variant_name,
        required_prompt_decode_axis=required_prompt_decode_axis,
        required_question_sparse_window_tokens=required_question_sparse_window_tokens,
        required_page_estimator=required_page_estimator,
        required_recall_multiplier=required_recall_multiplier,
    )
    if args.page_size != required_page_size:
        raise ValueError(
            f"{variant_name} requires --page-size={required_page_size}, "
            f"received {args.page_size}"
        )
    if args.token_budget != required_token_budget:
        raise ValueError(
            f"{variant_name} requires --token-budget={required_token_budget}, "
            f"received token_budget={args.token_budget}, retention_ratio={args.retention_ratio}"
        )
    if args.prompt_decode_axis != required_prompt_decode_axis:
        raise ValueError(
            f"{variant_name} requires --prompt-decode-axis={required_prompt_decode_axis}, "
            f"received {args.prompt_decode_axis}"
        )
    if args.question_sparse_window_tokens != required_question_sparse_window_tokens:
        raise ValueError(
            f"{variant_name} requires --question-sparse-window-tokens="
            f"{required_question_sparse_window_tokens}, received "
            f"{args.question_sparse_window_tokens}"
        )
    if args.page_estimator != required_page_estimator:
        raise ValueError(
            f"{variant_name} requires --page-estimator={required_page_estimator}, "
            f"received {args.page_estimator}"
        )
    if args.recall_multiplier != required_recall_multiplier:
        raise ValueError(
            f"{variant_name} requires --recall-multiplier={required_recall_multiplier}, "
            f"received {args.recall_multiplier}"
        )
    if args.sample_start < 0 or (args.sample_end is not None and args.sample_end <= args.sample_start):
        raise ValueError("invalid sample range")
    set_seed(args.seed)
    run_id = args.run_id or default_run_id("qwen3_quest_sim_ruler")
    output_dir, data_root = Path(args.output_dir), Path(args.data_root)
    lengths, datasets = parse_context_lengths(args.context_lengths), parse_csv(args.datasets)
    budgets = parse_int_map(args.max_new_tokens_map)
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
            actual = budgets.get(dataset, budgets["default"])
            if actual != expected:
                violations.append(f"{dataset} max_new_tokens={actual}, expected {expected}")
        if violations:
            raise ValueError("Strict RULER protocol preflight failed: " + "; ".join(violations))
    missing = [ruler_data_path(data_root, args.data_layout, n, d) for d in datasets for n in lengths
               if not ruler_data_path(data_root, args.data_layout, n, d).exists()]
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
            print("[Quest identity preflight] " + json.dumps(full_report, ensure_ascii=False))
    tokenizer = load_tokenizer(args.model_path, trust_remote_code=args.trust_remote_code)
    model = load_model(args.model_path, args.torch_dtype, args.device_map,
                       args.attn_implementation, args.trust_remote_code)
    cfg = config_summary(model, args.model_path, args.torch_dtype)
    cfg.update(vars(args)); cfg.update({
        "max_new_tokens_resolved_map": budgets,
        "strict_ruler_protocol": not args.allow_protocol_overrides,
        "record_identity_schema": "ruler_record_identity_v1",
        "identity_assigned_before_prediction": True,
        "identity_preflight": identity_preflight,
        "method": "QuestSimulation",
        "quest_workspace_variant": variant_name,
        "prompt_decode_axis": args.prompt_decode_axis,
        "question_sparse_window_tokens": args.question_sparse_window_tokens,
        "prompt_partition_policy": prompt_partition_policy,
        "prompt_partition_max_tokens": prompt_partition_max_tokens,
        "official_reference_revision": "01c1623bf9395009520874e989e29f683203b357",
        "kernel_speedup_claimable": False})
    append_jsonl(output_dir / f"{run_id}.config.jsonl", cfg)
    for dataset in datasets:
        for length in lengths:
            path = ruler_data_path(data_root, args.data_layout, length, dataset)
            if not path.exists(): continue
            rows = positioned_by_group[(dataset, length)]
            result_dir = output_dir / run_id / dataset / str(length)
            jsonl_path = result_dir / "QuestSimulation.jsonl"
            records = read_existing_records(jsonl_path)
            completed_uids, legacy_case_names = completed_record_identities(records)
            attempted, started = 0, time.perf_counter()
            for source_row_position, row in rows:
                index = row.get("index", source_row_position)
                legacy_case = f"{dataset}_{length}_{index}"
                case = f"{dataset}_{length}_row{source_row_position}_{index}"
                record_uid = make_record_uid(
                    dataset, length, source_row_position, index
                )
                if args.resume_skip_existing and is_completed_record(
                    record_uid=record_uid,
                    legacy_case_name=legacy_case,
                    completed_uids=completed_uids,
                    legacy_case_names=legacy_case_names,
                ):
                    continue
                attempted += 1
                prompt, metadata = build_ruler_prompt(tokenizer, row, args.prompt_mode)
                try:
                    dense_override = None
                    partition_fields = None
                    if prompt_partition_resolver is None:
                        encoded = tokenizer(
                            prompt, return_tensors="pt", add_special_tokens=False
                        )
                    else:
                        encoded, dense_override, partition_fields = (
                            prompt_partition_resolver(
                                tokenizer=tokenizer,
                                prompt_text=prompt,
                                dataset=dataset,
                            )
                        )
                    plan = resolve_page_plan(int(encoded["input_ids"].shape[-1]), args.page_size,
                                             args.token_budget, args.retention_ratio)
                    record = run_quest_case(
                        model=model, tokenizer=tokenizer, encoded=encoded, prompt_text=prompt,
                        plan=plan, output_dir=result_dir, run_id=run_id, case_name=case,
                        model_name=args.model_path, torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        max_new_tokens=budgets.get(dataset, budgets.get("default", args.max_new_tokens)),
                        subset=dataset, context_length_target=length, skip_layers=args.skip_layers,
                        min_pages=args.minimum_selected_pages, simulation_backend=args.simulation_backend,
                        page_estimator=args.page_estimator,
                        recall_multiplier=args.recall_multiplier,
                        prompt_decode_axis=args.prompt_decode_axis,
                        question_sparse_window_tokens=args.question_sparse_window_tokens,
                        dense_prefill_tokens_override=dense_override,
                        prompt_partition_fields=partition_fields,
                        extra_fields={"index": index,
                                      "source_row_position": source_row_position,
                                      "record_uid": record_uid,
                                      "quest_workspace_variant": variant_name,
                                      "answers": row.get("outputs", []),
                                      "ruler_declared_length": row.get("length"), **metadata})
                    record["pred"] = Path(record["generated_text_path"]).read_text(encoding="utf-8")
                    record["score"] = ruler_score(record["pred"], list(record["answers"]), dataset)
                    record["status"] = "ok"
                except (RuntimeError, ValueError, TypeError) as exc:
                    if torch.cuda.is_available(): torch.cuda.empty_cache()
                    record = {"timestamp_utc": utc_timestamp(), "run_id": run_id,
                              "benchmark_name": "RULER", "method": "QuestSimulation",
                              "subset": dataset, "case_name": case, "index": index,
                              "source_row_position": source_row_position,
                              "record_uid": record_uid,
                              "quest_workspace_variant": variant_name,
                              "prompt_decode_axis": args.prompt_decode_axis,
                              "question_sparse_window_tokens_requested":
                                  args.question_sparse_window_tokens,
                              "prompt_partition_policy": prompt_partition_policy,
                              "prompt_partition_max_tokens": prompt_partition_max_tokens,
                              "status": "error",
                              "error_type": type(exc).__name__, "error_message": str(exc), **metadata}
                append_jsonl(jsonl_path, record); records.append(record)
                print(json.dumps({k: record.get(k) for k in ("case_name", "status", "score", "error_message")}, ensure_ascii=False))
            summary = {"run_id": run_id, "benchmark_name": "RULER", "method": "QuestSimulation",
                       "quest_workspace_variant": variant_name,
                       "subset": dataset, "context_length_target": length,
                       "num_requested": len(rows), "num_attempted_this_process": attempted,
                       "dataset_wall_time_sec_this_process": round(time.perf_counter() - started, 6),
                       "page_size": args.page_size, "token_budget_requested": args.token_budget,
                       "page_budget_requested": (args.token_budget // args.page_size
                                                 if args.token_budget is not None else None),
                       "budget_mode": "fixed_token_budget" if args.token_budget is not None else "relative_retention",
                       "retention_ratio_requested": args.retention_ratio,
                       "simulation_backend": args.simulation_backend,
                       "page_estimator": args.page_estimator,
                       "recall_multiplier": args.recall_multiplier,
                       "prompt_decode_axis": args.prompt_decode_axis,
                       "question_sparse_window_tokens_requested":
                           args.question_sparse_window_tokens,
                       "prompt_partition_policy": prompt_partition_policy,
                       "prompt_partition_max_tokens": prompt_partition_max_tokens,
                       "skip_dense_layers": args.skip_layers,
                       "full_kv_retained": True, **summarize_ruler(records, dataset)}
            append_jsonl(output_dir / f"{run_id}.summary.jsonl", summary)
