#!/usr/bin/env python3
import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import torch

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from RULER.pred_pipeline.inference import (  # noqa: E402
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
from RULER.pred_pipeline.io import (  # noqa: E402
    completed_record_identities,
    is_completed_record,
    make_record_uid,
    parse_int_map,
    read_existing_records,
    read_jsonl_with_positions,
    ruler_data_path,
)
from RULER.pred_pipeline.official_settings import (  # noqa: E402
    RULER_DATASETS,
    RULER_MAX_NEW_TOKENS,
)
from RULER.pred_pipeline.scoring import ruler_score, summarize_ruler  # noqa: E402
from drop_utils import (  # noqa: E402
    periodic_window_keep_mask,
    random_keep_mask,
    random_window_keep_mask,
)
from kvdrop_utils import run_kv_drop_generation_case  # noqa: E402


DEFAULT_RULER_DATASETS = ",".join(RULER_DATASETS)
DEFAULT_MAX_NEW_TOKENS_MAP = ",".join(
    f"{dataset}:{limit}" for dataset, limit in RULER_MAX_NEW_TOKENS.items()
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="RULER baseline that drops KV tokens after full prefill and before decode."
    )
    parser.add_argument("--model-path", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--data-root", default="RULER/data/RULER_50")
    parser.add_argument(
        "--data-layout",
        default="task_first",
        choices=["length_first", "task_first"],
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Required from a variant entrypoint; common is not a formal workspace.",
    )
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--context-lengths", default="4096")
    parser.add_argument("--datasets", default=DEFAULT_RULER_DATASETS)
    parser.add_argument("--max-examples", type=int, default=0)
    parser.add_argument(
        "--sample-selection",
        choices=["first", "stratified_midpoint"],
        default="first",
    )
    parser.add_argument("--max-new-tokens", type=int, default=RULER_MAX_NEW_TOKENS["default"])
    parser.add_argument(
        "--prompt-mode",
        choices=[
            "chat",
            "chat_with_answer_prefix",
            "official_raw",
            "official_raw_with_answer_prefix",
        ],
        default="chat_with_answer_prefix",
        help=(
            "How to build the model prompt from each RULER row. "
            "chat matches the previous local runner; official_raw matches "
            "NVIDIA/RULER call_api.py raw input dispatch; *_with_answer_prefix "
            "appends the stored row answer_prefix before generation."
        ),
    )
    parser.add_argument(
        "--max-new-tokens-map",
        default=DEFAULT_MAX_NEW_TOKENS_MAP,
        help="Per-dataset generation limits from the shared official RULER settings.",
    )
    parser.add_argument("--torch-dtype", default="bfloat16")
    parser.add_argument("--device-map", default="auto")
    parser.add_argument(
        "--attn-implementation",
        default="sdpa",
        choices=["auto", "sdpa", "flash_attention_2", "eager"],
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--resume-skip-existing", action="store_true")
    parser.add_argument("--require-all-data-files", action="store_true")
    parser.add_argument(
        "--drop-mode",
        choices=["random_window", "random", "window"],
        default="random_window",
    )
    parser.add_argument("--drop-ratio", type=float, default=None)
    parser.add_argument("--drop-count", type=int, default=None)
    parser.add_argument("--drop-seed", type=int, default=42)
    parser.add_argument(
        "--random-mask-scope",
        choices=["case", "length", "global"],
        default="case",
        help="Controls the deterministic salt used with --drop-seed.",
    )
    parser.add_argument("--drop-window-size", type=int, default=128)
    parser.add_argument("--drop-stride", type=int, default=None)
    parser.add_argument("--drop-offset", type=int, default=0)
    parser.add_argument(
        "--protect-head-tokens",
        type=int,
        default=16,
        help="Always keep this many leading KV tokens as attention sink.",
    )
    parser.add_argument(
        "--protect-tail-tokens",
        type=int,
        default=0,
        help="Optional tail protection; default 0 means no forced recent-token keep.",
    )
    parser.add_argument(
        "--protect-answer-prefix",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Keep the RULER answer_prefix scaffold out of KV dropping. "
            "This does not protect recent context tokens."
        ),
    )
    parser.add_argument(
        "--protect-generation-prompt-tokens",
        type=int,
        default=8,
        help=(
            "Extra suffix tokens to protect before answer_prefix in chat modes, "
            "covering the assistant generation prompt scaffold."
        ),
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    if args.output_dir is None:
        raise ValueError(
            "Shared KVDrop runner requires a variant output directory; use "
            "kvdrop/ratio05/run_ruler.py or kvdrop/fixed2048/run_ruler.py"
        )
    if args.drop_mode in {"random", "random_window"} and (
        args.drop_ratio is None and args.drop_count is None
    ):
        raise ValueError(f"{args.drop_mode} drop requires --drop-ratio or --drop-count")
    if args.drop_mode == "random_window" and args.drop_window_size is None:
        raise ValueError("random_window drop requires --drop-window-size")
    if args.drop_mode == "window" and (
        args.drop_window_size is None or args.drop_stride is None
    ):
        raise ValueError("window drop requires --drop-window-size and --drop-stride")


def mask_salt(
    *,
    scope: str,
    case_name: str,
    context_length: int,
    total_tokens: int,
) -> str:
    if scope == "global":
        return ""
    if scope == "length":
        return f"{context_length}:{total_tokens}"
    return case_name


def build_keep_mask(
    *,
    args: argparse.Namespace,
    total_tokens: int,
    case_name: str,
    context_length: int,
    protect_tail_tokens: int,
) -> Tuple[List[bool], Dict[str, object]]:
    if args.drop_mode == "window":
        keep, metadata = periodic_window_keep_mask(
            total_tokens=total_tokens,
            drop_window_size=int(args.drop_window_size),
            drop_stride=int(args.drop_stride),
            drop_offset=args.drop_offset,
            protect_head_tokens=args.protect_head_tokens,
            protect_tail_tokens=protect_tail_tokens,
        )
    elif args.drop_mode == "random_window":
        salt = mask_salt(
            scope=args.random_mask_scope,
            case_name=case_name,
            context_length=context_length,
            total_tokens=total_tokens,
        )
        keep, metadata = random_window_keep_mask(
            total_tokens=total_tokens,
            drop_ratio=args.drop_ratio,
            drop_count=args.drop_count,
            drop_window_size=int(args.drop_window_size),
            drop_stride=args.drop_stride,
            drop_offset=args.drop_offset,
            protect_head_tokens=args.protect_head_tokens,
            protect_tail_tokens=protect_tail_tokens,
            seed=args.drop_seed,
            salt=salt,
        )
        metadata["random_mask_scope"] = args.random_mask_scope
    else:
        salt = mask_salt(
            scope=args.random_mask_scope,
            case_name=case_name,
            context_length=context_length,
            total_tokens=total_tokens,
        )
        keep, metadata = random_keep_mask(
            total_tokens=total_tokens,
            drop_ratio=args.drop_ratio,
            drop_count=args.drop_count,
            protect_head_tokens=args.protect_head_tokens,
            protect_tail_tokens=protect_tail_tokens,
            seed=args.drop_seed,
            salt=salt,
        )
        metadata["random_mask_scope"] = args.random_mask_scope
    metadata.update(
        {
            "original_kv_tokens": metadata["original_input_tokens"],
            "kv_tokens_after_drop": metadata["tokens_after_drop"],
            "kept_kv_tokens": metadata["kept_tokens"],
            "dropped_kv_tokens": metadata["dropped_tokens"],
        }
    )
    return keep, metadata


def answer_prefix_suffix_tokens(
    tokenizer,
    prompt_text: str,
    prompt_metadata: Dict[str, object],
    full_token_count: int,
) -> int:
    answer_prefix = str(prompt_metadata.get("answer_prefix") or "")
    if not prompt_metadata.get("uses_answer_prefix") or not answer_prefix:
        return 0
    if not prompt_text.endswith(answer_prefix):
        return 0
    prompt_without_prefix = prompt_text[: -len(answer_prefix)]
    encoded = tokenizer(
        prompt_without_prefix,
        return_tensors="pt",
        add_special_tokens=False,
    )
    return max(full_token_count - int(encoded["input_ids"].shape[-1]), 0)


def effective_tail_protection(
    *,
    args: argparse.Namespace,
    tokenizer,
    prompt_text: str,
    prompt_metadata: Dict[str, object],
    full_token_count: int,
) -> Dict[str, object]:
    answer_prefix_tokens = answer_prefix_suffix_tokens(
        tokenizer,
        prompt_text,
        prompt_metadata,
        full_token_count,
    )
    generation_prompt_tokens = (
        args.protect_generation_prompt_tokens
        if prompt_metadata.get("uses_chat_template") and args.protect_answer_prefix
        else 0
    )
    answer_prefix_tail_tokens = (
        answer_prefix_tokens + generation_prompt_tokens
        if args.protect_answer_prefix
        else 0
    )
    return {
        "protect_tail_tokens_requested": args.protect_tail_tokens,
        "protect_answer_prefix": args.protect_answer_prefix,
        "answer_prefix_token_count": answer_prefix_tokens,
        "protect_generation_prompt_tokens": generation_prompt_tokens,
        "answer_prefix_tail_protect_tokens": answer_prefix_tail_tokens,
        "effective_protect_tail_tokens": max(
            args.protect_tail_tokens,
            answer_prefix_tail_tokens,
        ),
    }


def error_record(
    *,
    run_id: str,
    case_name: str,
    context_length_target: int,
    dataset: str,
    model_name: str,
    torch_dtype: str,
    attn_implementation: str,
    exc: BaseException,
    drop_metadata: Dict[str, object],
    prompt_metadata: Dict[str, object] | None = None,
) -> Dict[str, object]:
    return {
        "timestamp_utc": utc_timestamp(),
        "run_id": run_id,
        "benchmark_name": "RULER",
        "subset": dataset,
        "case_name": case_name,
        "model_name": model_name,
        "model_dtype": torch_dtype,
        "attn_implementation": attn_implementation,
        "method": "PostPrefillKVDrop",
        "compression_ratio": drop_metadata.get("drop_ratio_actual"),
        "active_budget": drop_metadata.get("kv_tokens_after_drop"),
        "use_cache": True,
        "context_length_target": context_length_target,
        "status": "error",
        "error_type": type(exc).__name__,
        "error_message": str(exc),
        **drop_metadata,
        **(prompt_metadata or {}),
    }


def main() -> None:
    args = parse_args()
    validate_args(args)
    set_seed(args.seed)
    run_id = args.run_id or default_run_id("qwen3_kvdrop_ruler")
    output_dir = Path(args.output_dir)
    data_root = Path(args.data_root)
    context_lengths = parse_context_lengths(args.context_lengths)
    datasets = parse_csv(args.datasets)
    max_new_tokens_map = parse_int_map(args.max_new_tokens_map)
    missing_files = [
        ruler_data_path(data_root, args.data_layout, context_length, dataset)
        for context_length in context_lengths
        for dataset in datasets
        if not ruler_data_path(data_root, args.data_layout, context_length, dataset).exists()
    ]
    if missing_files and args.require_all_data_files:
        missing_text = "\n".join(str(path) for path in missing_files)
        raise FileNotFoundError(
            "Requested RULER data files are missing; refusing to start model load:\n"
            f"{missing_text}"
        )

    print(f"[RULER PostPrefillKVDrop] run_id={run_id}")
    print(f"[RULER PostPrefillKVDrop] loading tokenizer: {args.model_path}")
    tokenizer = load_tokenizer(args.model_path, trust_remote_code=args.trust_remote_code)

    print(f"[RULER PostPrefillKVDrop] loading model: {args.model_path}")
    model = load_model(
        args.model_path,
        torch_dtype=args.torch_dtype,
        device_map=args.device_map,
        attn_implementation=args.attn_implementation,
        trust_remote_code=args.trust_remote_code,
    )
    summary = config_summary(model, args.model_path, args.torch_dtype)
    summary.update(vars(args))
    summary["max_new_tokens_resolved_map"] = max_new_tokens_map
    summary["method"] = "PostPrefillKVDrop"
    print("[RULER PostPrefillKVDrop] verified model config:")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    append_jsonl(output_dir / f"{run_id}.config.jsonl", summary)

    for dataset in datasets:
        for context_length in context_lengths:
            data_file = ruler_data_path(data_root, args.data_layout, context_length, dataset)
            if not data_file.exists():
                print(f"[RULER PostPrefillKVDrop] missing data file, skip: {data_file}")
                continue

            positioned_rows = read_jsonl_with_positions(
                data_file, args.max_examples, args.sample_selection
            )
            result_dir = output_dir / run_id / dataset / str(context_length)
            jsonl_path = result_dir / "PostPrefillKVDrop.jsonl"
            existing_records = read_existing_records(jsonl_path)
            completed_uids, legacy_case_names = completed_record_identities(existing_records)
            dataset_records = list(existing_records)

            print(
                f"[RULER PostPrefillKVDrop] running context={context_length} "
                f"dataset={dataset} examples={len(positioned_rows)}"
            )
            dataset_wall_start = time.perf_counter()
            attempted_this_process = 0
            for local_idx, (source_row_position, row) in enumerate(positioned_rows):
                index = row.get("index", local_idx)
                case_name = f"{dataset}_{context_length}_{index}"
                record_uid = make_record_uid(
                    dataset, context_length, source_row_position, index
                )
                if args.resume_skip_existing and is_completed_record(
                    record_uid=record_uid,
                    legacy_case_name=case_name,
                    completed_uids=completed_uids,
                    legacy_case_names=legacy_case_names,
                ):
                    print(f"[RULER PostPrefillKVDrop] resume skip existing ok case: {case_name}")
                    continue
                attempted_this_process += 1

                prompt_text, prompt_metadata = build_ruler_prompt(
                    tokenizer,
                    row,
                    args.prompt_mode,
                )
                encoded = tokenizer(
                    prompt_text,
                    return_tensors="pt",
                    add_special_tokens=False,
                )
                input_token_count = int(encoded["input_ids"].shape[-1])
                tail_protection = effective_tail_protection(
                    args=args,
                    tokenizer=tokenizer,
                    prompt_text=prompt_text,
                    prompt_metadata=prompt_metadata,
                    full_token_count=input_token_count,
                )
                keep_mask, drop_metadata = build_keep_mask(
                    args=args,
                    total_tokens=input_token_count,
                    case_name=case_name,
                    context_length=context_length,
                    protect_tail_tokens=int(
                        tail_protection["effective_protect_tail_tokens"]
                    ),
                )
                drop_metadata.update(tail_protection)

                try:
                    record = run_kv_drop_generation_case(
                        model=model,
                        tokenizer=tokenizer,
                        encoded=encoded,
                        prompt_text=prompt_text,
                        kv_keep_mask=keep_mask,
                        output_dir=result_dir,
                        run_id=run_id,
                        case_name=case_name,
                        model_name=args.model_path,
                        torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        max_new_tokens=max_new_tokens_map.get(
                            dataset,
                            max_new_tokens_map.get("default", args.max_new_tokens),
                        ),
                        benchmark_name="RULER",
                        subset=dataset,
                        context_length_target=context_length,
                        method="PostPrefillKVDrop",
                        compression_ratio=drop_metadata["drop_ratio_actual"],
                        active_budget=drop_metadata["kv_tokens_after_drop"],
                        extra_fields={
                            "index": index,
                            "source_row_position": source_row_position,
                            "record_uid": record_uid,
                            "ruler_declared_length": row.get("length"),
                            "ruler_declared_length_w_model_temp": row.get(
                                "length_w_model_temp"
                            ),
                            "answers": row.get("outputs", []),
                            **prompt_metadata,
                            **drop_metadata,
                        },
                    )
                    generated_path = record["generated_text_path"]
                    record["pred"] = Path(str(generated_path)).read_text(encoding="utf-8")
                    record["score"] = ruler_score(
                        str(record["pred"]),
                        list(record.get("answers", [])),
                        dataset,
                    )
                    record["status"] = "ok"
                except torch.cuda.OutOfMemoryError as exc:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    record = error_record(
                        run_id=run_id,
                        case_name=case_name,
                        context_length_target=context_length,
                        dataset=dataset,
                        model_name=args.model_path,
                        torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        exc=exc,
                        drop_metadata=drop_metadata,
                        prompt_metadata=prompt_metadata,
                    )
                except RuntimeError as exc:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    record = error_record(
                        run_id=run_id,
                        case_name=case_name,
                        context_length_target=context_length,
                        dataset=dataset,
                        model_name=args.model_path,
                        torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        exc=exc,
                        drop_metadata=drop_metadata,
                        prompt_metadata=prompt_metadata,
                    )
                except ValueError as exc:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    record = error_record(
                        run_id=run_id,
                        case_name=case_name,
                        context_length_target=context_length,
                        dataset=dataset,
                        model_name=args.model_path,
                        torch_dtype=args.torch_dtype,
                        attn_implementation=args.attn_implementation,
                        exc=exc,
                        drop_metadata=drop_metadata,
                        prompt_metadata=prompt_metadata,
                    )

                record.setdefault("source_row_position", source_row_position)
                record.setdefault("record_uid", record_uid)
                append_jsonl(jsonl_path, record)
                dataset_records.append(record)
                print(
                    json.dumps(
                        {
                            "case_name": record["case_name"],
                            "status": record.get("status"),
                            "score": record.get("score"),
                            "input_tokens": record.get("input_tokens"),
                            "active_visible_len": record.get("active_visible_len"),
                            "dropped_kv_tokens": record.get("dropped_kv_tokens"),
                            "drop_ratio_actual": record.get("drop_ratio_actual"),
                            "error_message": record.get("error_message"),
                        },
                        ensure_ascii=False,
                    )
                )

            ok_records = [record for record in dataset_records if record.get("status") == "ok"]
            generated_seconds = [
                float(record["total_generate_latency_sec"])
                for record in ok_records
                if record.get("total_generate_latency_sec") is not None
            ]
            drop_ratios = [
                float(record["drop_ratio_actual"])
                for record in ok_records
                if record.get("drop_ratio_actual") is not None
            ]
            dataset_wall_time_sec = round(time.perf_counter() - dataset_wall_start, 6)
            summary_row = {
                "run_id": run_id,
                "benchmark_name": "RULER",
                "method": "PostPrefillKVDrop",
                "prompt_mode": args.prompt_mode,
                "context_length_target": context_length,
                "subset": dataset,
                "num_requested": len(positioned_rows),
                "num_attempted_this_process": attempted_this_process,
                "dataset_wall_time_sec_this_process": dataset_wall_time_sec,
                "sum_generate_latency_sec_ok": round(sum(generated_seconds), 6),
                "avg_generate_sec_per_ok": round(sum(generated_seconds) / len(generated_seconds), 6)
                if generated_seconds
                else None,
                "drop_mode": args.drop_mode,
                "drop_ratio_requested": args.drop_ratio,
                "drop_count_requested": args.drop_count,
                "drop_seed": args.drop_seed,
                "random_mask_scope": args.random_mask_scope,
                "drop_window_size": args.drop_window_size,
                "drop_stride": args.drop_stride,
                "drop_offset": args.drop_offset,
                "protect_head_tokens": args.protect_head_tokens,
                "protect_tail_tokens": args.protect_tail_tokens,
                "protect_answer_prefix": args.protect_answer_prefix,
                "protect_generation_prompt_tokens": args.protect_generation_prompt_tokens,
                "avg_drop_ratio_actual_ok": round(sum(drop_ratios) / len(drop_ratios), 6)
                if drop_ratios
                else None,
                **summarize_ruler(dataset_records, dataset),
            }
            append_jsonl(output_dir / f"{run_id}.summary.jsonl", summary_row)
            print(
                f"[RULER PostPrefillKVDrop] summary "
                f"{json.dumps(summary_row, ensure_ascii=False)}"
            )

    print(f"[RULER PostPrefillKVDrop] wrote results under {output_dir / run_id}")


if __name__ == "__main__":
    main()
