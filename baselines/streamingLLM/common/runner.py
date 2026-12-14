from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any, Optional

import torch

from RULER.pred_pipeline.inference import (
    DEFAULT_MODEL_NAME,
    append_jsonl,
    build_ruler_prompt,
    config_summary,
    default_run_id,
    load_model,
    load_tokenizer,
    parse_context_lengths,
    parse_csv,
    set_seed,
    utc_timestamp,
)
from RULER.pred_pipeline.io import (
    completed_record_identities,
    is_completed_record,
    make_record_uid,
    parse_int_map,
    read_existing_records,
    read_jsonl_with_positions,
    ruler_data_path,
)
from RULER.pred_pipeline.official_settings import RULER_DATASETS
from RULER.pred_pipeline.scoring import ruler_score, summarize_ruler
from streamingLLM.common.cache_policy import resolve_cache_plan
from streamingLLM.common.generation import run_streaming_case
from streamingLLM.common.qwen3_pos_shift import enable_qwen3_pos_shift_attention


def parse_args(variant: str, argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f"StreamingLLM {variant} RULER runner")
    parser.add_argument("--model-path", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--data-root", default="RULER/data/RULER_50")
    parser.add_argument("--data-layout", default="task_first", choices=["task_first", "length_first"])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--context-lengths", default="4096")
    parser.add_argument("--datasets", default=",".join(RULER_DATASETS))
    parser.add_argument("--max-examples", type=int, default=0)
    parser.add_argument("--sample-start", type=int, default=0)
    parser.add_argument("--sample-end", type=int, default=None)
    parser.add_argument("--sample-selection", choices=["first", "stratified_midpoint"], default="first")
    parser.add_argument("--max-new-tokens", type=int, default=128)
    parser.add_argument(
        "--max-new-tokens-map",
        default="default:128,vt:30,cwe:120,fwe:50,qa_1:32,qa_2:32",
        help="Per-task RULER generation budgets; defaults to the shared official protocol.",
    )
    parser.add_argument("--prompt-mode", default="chat_with_answer_prefix", choices=["chat_with_answer_prefix"])
    parser.add_argument("--torch-dtype", default="bfloat16")
    parser.add_argument("--device-map", default="auto")
    parser.add_argument("--attn-implementation", default="sdpa", choices=["auto", "sdpa", "eager"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--resume-skip-existing", action="store_true")
    parser.add_argument("--require-all-data-files", action="store_true")
    parser.add_argument("--start-size", type=int, default=4)
    parser.add_argument("--protect-generation-prompt-tokens", type=int, default=8)
    budget = parser.add_mutually_exclusive_group(required=True)
    budget.add_argument("--compression-ratio", type=float)
    budget.add_argument("--cache-capacity", type=int)
    parser.add_argument(
        "--prefill-chunk-size",
        type=int,
        default=1 if variant == "online" else 0,
        help="Online default 1 is the official token-stream semantic; ignored by postprefill.",
    )
    parser.add_argument("--position-shift", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args(argv)


def error_record(args: argparse.Namespace, variant: str, workspace_variant: Optional[str],
                 run_id: str, case_name: str, dataset: str, context_length: int,
                 exc: BaseException, prompt_metadata: dict[str, Any]) -> dict[str, Any]:
    return {
        "timestamp_utc": utc_timestamp(), "run_id": run_id, "benchmark_name": "RULER",
        "subset": dataset, "case_name": case_name, "model_name": args.model_path,
        "model_dtype": args.torch_dtype, "attn_implementation": args.attn_implementation,
        "method": "StreamingLLMOnline" if variant == "online" else "StreamingLLMPostPrefill",
        "streamingllm_variant": variant, "context_length_target": context_length,
        "streamingllm_workspace_variant": workspace_variant,
        "start_size": args.start_size, "compression_ratio_requested": args.compression_ratio,
        "cache_capacity_requested": args.cache_capacity, "status": "error",
        "error_type": type(exc).__name__, "error_message": str(exc), **prompt_metadata,
    }


def run(variant: str, argv: Optional[list[str]] = None,
        workspace_variant: Optional[str] = None) -> None:
    args = parse_args(variant, argv)
    if args.start_size < 0:
        raise ValueError("--start-size must be non-negative")
    if variant == "online" and args.prefill_chunk_size <= 0:
        raise ValueError("--prefill-chunk-size must be positive")
    set_seed(args.seed)
    prefix = "qwen3_streamingllm_online_ruler" if variant == "online" else "qwen3_streamingllm_postprefill_ruler"
    run_id = args.run_id or default_run_id(prefix)
    output_dir = Path(args.output_dir)
    data_root = Path(args.data_root)
    context_lengths = parse_context_lengths(args.context_lengths)
    datasets = parse_csv(args.datasets)
    max_new_tokens_map = parse_int_map(args.max_new_tokens_map)
    missing = [ruler_data_path(data_root, args.data_layout, length, dataset)
               for dataset in datasets for length in context_lengths
               if not ruler_data_path(data_root, args.data_layout, length, dataset).exists()]
    if missing and args.require_all_data_files:
        raise FileNotFoundError("Requested RULER files missing:\n" + "\n".join(map(str, missing)))

    print(f"[StreamingLLM {variant}] run_id={run_id}")
    tokenizer = load_tokenizer(args.model_path, trust_remote_code=args.trust_remote_code)
    model = load_model(args.model_path, args.torch_dtype, args.device_map,
                       args.attn_implementation, args.trust_remote_code)
    if not args.position_shift:
        raise ValueError(
            "Official-mechanism runs require --position-shift so Qwen3 uses "
            "unrotated-key positional-shift attention"
        )
    if variant == "online":
        enable_qwen3_pos_shift_attention(model)
    cfg = config_summary(model, args.model_path, args.torch_dtype)
    cfg.update(vars(args))
    cfg["max_new_tokens_resolved_map"] = max_new_tokens_map
    cfg.update({"streamingllm_variant": variant,
                "streamingllm_workspace_variant": workspace_variant,
                "mechanism_fidelity": "online_official_mechanism" if variant == "online" else "postprefill_proxy",
                "official_reference_revision": "2e5042606d69933d88fbf909bd77907456b9b4dd"})
    append_jsonl(output_dir / f"{run_id}.config.jsonl", cfg)

    result_name = "StreamingLLMOnline.jsonl" if variant == "online" else "StreamingLLMPostPrefill.jsonl"
    for dataset in datasets:
        for context_length in context_lengths:
            data_file = ruler_data_path(data_root, args.data_layout, context_length, dataset)
            if not data_file.exists():
                continue
            positioned_rows = read_jsonl_with_positions(
                data_file, args.max_examples, args.sample_selection
            )
            if args.sample_start < 0:
                raise ValueError("--sample-start must be non-negative")
            if args.sample_end is not None and args.sample_end <= args.sample_start:
                raise ValueError("--sample-end must be greater than --sample-start")
            positioned_rows = positioned_rows[args.sample_start : args.sample_end]
            result_dir = output_dir / run_id / dataset / str(context_length)
            jsonl_path = result_dir / result_name
            records = read_existing_records(jsonl_path)
            completed_uids, legacy_case_names = completed_record_identities(records)
            attempted = 0
            wall_start = time.perf_counter()
            for local_idx, (source_row_position, row) in enumerate(positioned_rows):
                index = row.get("index", local_idx)
                record_uid = make_record_uid(
                    dataset, context_length, source_row_position, index
                )
                case_name = f"{dataset}_{context_length}_{index}"
                if args.resume_skip_existing and is_completed_record(
                    record_uid=record_uid,
                    legacy_case_name=case_name,
                    completed_uids=completed_uids,
                    legacy_case_names=legacy_case_names,
                ):
                    continue
                attempted += 1
                prompt_text, prompt_metadata = build_ruler_prompt(tokenizer, row, args.prompt_mode)
                encoded = tokenizer(prompt_text, return_tensors="pt", add_special_tokens=False)
                try:
                    plan = resolve_cache_plan(
                        input_tokens=int(encoded["input_ids"].shape[-1]), start_size=args.start_size,
                        compression_ratio=args.compression_ratio, cache_capacity=args.cache_capacity)
                    answer_prefix_tokens = len(tokenizer.encode(
                        str(prompt_metadata.get("answer_prefix") or ""), add_special_tokens=False
                    ))
                    protected_suffix_tokens = answer_prefix_tokens + args.protect_generation_prompt_tokens
                    if plan.recent_size < protected_suffix_tokens:
                        raise ValueError(
                            f"recent_size={plan.recent_size} cannot protect required suffix "
                            f"tokens={protected_suffix_tokens}"
                        )
                    record = run_streaming_case(
                        variant=variant, model=model, tokenizer=tokenizer, encoded=encoded,
                        prompt_text=prompt_text, plan=plan,
                        prefill_chunk_size=args.prefill_chunk_size if variant == "online" else int(encoded["input_ids"].shape[-1]),
                        rerotate=args.position_shift, output_dir=result_dir, run_id=run_id,
                        case_name=case_name, model_name=args.model_path, torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        max_new_tokens=max_new_tokens_map.get(dataset, max_new_tokens_map.get("default", args.max_new_tokens)),
                        subset=dataset, context_length_target=context_length,
                        extra_fields={"index": index,
                                      "source_row_position": source_row_position,
                                      "record_uid": record_uid,
                                      "streamingllm_workspace_variant": workspace_variant,
                                      "answers": row.get("outputs", []),
                                      "ruler_declared_length": row.get("length"),
                                      "ruler_declared_length_w_model_temp": row.get("length_w_model_temp"),
                                      "answer_prefix_tokens": answer_prefix_tokens,
                                      "protected_suffix_tokens": protected_suffix_tokens,
                                      "protect_generation_prompt_tokens": args.protect_generation_prompt_tokens,
                                      **prompt_metadata})
                    record["pred"] = Path(str(record["generated_text_path"])).read_text(encoding="utf-8")
                    record["score"] = ruler_score(str(record["pred"]), list(record["answers"]), dataset)
                    record["status"] = "ok"
                except (RuntimeError, ValueError, TypeError) as exc:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    record = error_record(
                        args, variant, workspace_variant, run_id, case_name,
                        dataset, context_length, exc, prompt_metadata,
                    )
                record.setdefault("source_row_position", source_row_position)
                record.setdefault("record_uid", record_uid)
                append_jsonl(jsonl_path, record)
                records.append(record)
                print(json.dumps({k: record.get(k) for k in
                                  ("case_name", "status", "score", "input_tokens", "cache_capacity", "error_message")},
                                 ensure_ascii=False))

            summary = {
                "run_id": run_id, "benchmark_name": "RULER",
                "method": "StreamingLLMOnline" if variant == "online" else "StreamingLLMPostPrefill",
                "streamingllm_variant": variant, "subset": dataset,
                "streamingllm_workspace_variant": workspace_variant,
                "context_length_target": context_length, "num_requested": len(positioned_rows),
                "sample_start": args.sample_start, "sample_end": args.sample_end,
                "num_attempted_this_process": attempted,
                "dataset_wall_time_sec_this_process": round(time.perf_counter() - wall_start, 6),
                "start_size": args.start_size, "compression_ratio_requested": args.compression_ratio,
                "retention_ratio_requested": 1.0 - args.compression_ratio
                if args.compression_ratio is not None else None,
                "budget_mode": "relative_compression"
                if args.compression_ratio is not None else "fixed_capacity",
                "cache_capacity_requested": args.cache_capacity,
                "prefill_chunk_size": args.prefill_chunk_size if variant == "online" else None,
                "position_shift": args.position_shift, **summarize_ruler(records, dataset),
            }
            ok_records = [record for record in records if record.get("status") == "ok"]
            if ok_records:
                summary["avg_cache_capacity_actual_ok"] = round(
                    sum(int(record["cache_capacity"]) for record in ok_records) / len(ok_records), 6
                )
                summary["avg_retention_ratio_actual_ok"] = round(
                    sum(float(record["retention_ratio_actual"]) for record in ok_records) / len(ok_records), 6
                )
                summary["avg_compression_ratio_actual_ok"] = round(
                    sum(float(record["compression_ratio"]) for record in ok_records) / len(ok_records), 6
                )
            append_jsonl(output_dir / f"{run_id}.summary.jsonl", summary)
            print(f"[StreamingLLM {variant}] summary {json.dumps(summary, ensure_ascii=False)}")
