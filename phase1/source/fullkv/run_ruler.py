#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Dict

import torch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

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
    run_fullkv_case,
    set_seed,
    utc_timestamp,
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


DEFAULT_RULER_DATASETS = ",".join(RULER_DATASETS)
DEFAULT_MAX_NEW_TOKENS_MAP = ",".join(
    f"{dataset}:{limit}" for dataset, limit in RULER_MAX_NEW_TOKENS.items()
)
PIPELINE_SOURCE_FILES = (
    "fullkv/run_ruler.py",
    "RULER/pred_pipeline/inference.py",
    "RULER/pred_pipeline/io.py",
    "RULER/pred_pipeline/official_settings.py",
    "RULER/pred_pipeline/scoring.py",
)


def pipeline_source_sha256() -> str:
    digest = hashlib.sha256()
    for relative in PIPELINE_SOURCE_FILES:
        path = REPO_ROOT / relative
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Qwen3 FullKV RULER smoke runner using local RULER jsonl files."
    )
    parser.add_argument("--model-path", default=DEFAULT_MODEL_NAME)
    parser.add_argument("--data-root", default="RULER/data/RULER_50")
    parser.add_argument(
        "--data-layout",
        default="task_first",
        choices=["length_first", "task_first"],
        help="length_first expects <root>/<length>/<task>.jsonl; task_first expects <root>/<task>/<length>.jsonl.",
    )
    parser.add_argument("--output-dir", default="fullkv/ruler_results/pred")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--context-lengths", default="4096")
    parser.add_argument("--datasets", default=DEFAULT_RULER_DATASETS)
    parser.add_argument(
        "--max-examples",
        type=int,
        default=0,
        help="Number of examples per dataset. Use 0 for all available examples.",
    )
    parser.add_argument(
        "--sample-selection",
        choices=["first", "stratified_midpoint"],
        default="first",
        help=(
            "Selection strategy when --max-examples is positive. "
            "stratified_midpoint samples evenly across the file."
        ),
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
        help=(
            "Per-dataset generation limits. "
            "Defaults are defined in RULER/pred_pipeline/official_settings.py."
        ),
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
    parser.add_argument(
        "--resume-skip-existing",
        action="store_true",
        help="When rerunning the same run_id, skip samples already recorded as status=ok.",
    )
    parser.add_argument(
        "--require-all-data-files",
        action="store_true",
        help="Fail before model loading if any requested task/length JSONL file is missing.",
    )
    return parser.parse_args()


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
        "method": "FullKV",
        "compression_ratio": 0,
        "active_budget": "full",
        "use_cache": True,
        "context_length_target": context_length_target,
        "status": "error",
        "error_type": type(exc).__name__,
        "error_message": str(exc),
        **(prompt_metadata or {}),
    }


def main() -> None:
    args = parse_args()
    set_seed(args.seed)
    run_id = args.run_id or default_run_id("qwen3_fullkv_ruler")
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

    positioned_inputs = {}
    data_preflight = []
    for dataset in datasets:
        for context_length in context_lengths:
            data_file = ruler_data_path(
                data_root, args.data_layout, context_length, dataset
            )
            if not data_file.exists():
                continue
            positioned_rows = read_jsonl_with_positions(
                data_file, args.max_examples, args.sample_selection
            )
            positioned_inputs[(dataset, context_length)] = positioned_rows
            data_preflight.append(
                preflight_positioned_rows(dataset, context_length, positioned_rows)
            )

    print("[RULER FullKV] data identity preflight:")
    print(json.dumps(data_preflight, indent=2, ensure_ascii=False))

    print(f"[RULER FullKV] run_id={run_id}")
    print(f"[RULER FullKV] loading tokenizer: {args.model_path}")
    tokenizer = load_tokenizer(args.model_path, trust_remote_code=args.trust_remote_code)

    print(f"[RULER FullKV] loading model: {args.model_path}")
    model = load_model(
        args.model_path,
        torch_dtype=args.torch_dtype,
        device_map=args.device_map,
        attn_implementation=args.attn_implementation,
        trust_remote_code=args.trust_remote_code,
    )
    summary = config_summary(model, args.model_path, args.torch_dtype)
    summary.update(vars(args))
    summary["data_identity_preflight"] = data_preflight
    summary["pipeline_source_files"] = list(PIPELINE_SOURCE_FILES)
    summary["pipeline_source_sha256"] = pipeline_source_sha256()
    summary["max_new_tokens_resolved_map"] = max_new_tokens_map
    summary["method"] = "FullKV"
    print("[RULER FullKV] verified model config:")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    append_jsonl(output_dir / f"{run_id}.config.jsonl", summary)

    all_summaries = []
    process_error_count = 0
    for dataset in datasets:
        for context_length in context_lengths:
            data_file = ruler_data_path(data_root, args.data_layout, context_length, dataset)
            if not data_file.exists():
                print(f"[RULER FullKV] missing data file, skip: {data_file}")
                continue

            positioned_rows = positioned_inputs[(dataset, context_length)]
            result_dir = output_dir / run_id / dataset / str(context_length)
            jsonl_path = result_dir / "FullKV.jsonl"
            existing_records = read_existing_records(jsonl_path)
            completed_uids, legacy_case_names = completed_record_identities(existing_records)
            dataset_records = list(existing_records)

            print(
                f"[RULER FullKV] running context={context_length} "
                f"dataset={dataset} examples={len(positioned_rows)}"
            )
            dataset_wall_start = time.perf_counter()
            attempted_this_process = 0
            errors_this_process = 0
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
                    print(f"[RULER FullKV] resume skip existing ok case: {case_name}")
                    continue
                attempted_this_process += 1
                prompt_text, prompt_metadata = build_ruler_prompt(
                    tokenizer,
                    row,
                    args.prompt_mode,
                )
                try:
                    record = run_fullkv_case(
                        model=model,
                        tokenizer=tokenizer,
                        prompt_text=prompt_text,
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
                        prompt_metadata=prompt_metadata,
                    )

                record.setdefault("source_row_position", source_row_position)
                record.setdefault("record_uid", record_uid)
                if record.get("status") != "ok":
                    errors_this_process += 1
                    process_error_count += 1
                append_jsonl(jsonl_path, record)
                dataset_records.append(record)
                print(json.dumps({
                    "case_name": record["case_name"],
                    "status": record.get("status"),
                    "score": record.get("score"),
                    "input_tokens": record.get("input_tokens"),
                    "peak_gpu_memory_reserved_gib": record.get("peak_gpu_memory_reserved_gib"),
                    "error_message": record.get("error_message"),
                }, ensure_ascii=False))

            dataset_wall_time_sec = round(time.perf_counter() - dataset_wall_start, 6)
            ok_records = [record for record in dataset_records if record.get("status") == "ok"]
            generated_seconds = [
                float(record["total_generate_latency_sec"])
                for record in ok_records
                if record.get("total_generate_latency_sec") is not None
            ]
            avg_wall_sec_per_attempt = (
                round(dataset_wall_time_sec / attempted_this_process, 6)
                if attempted_this_process
                else None
            )
            avg_generate_sec_per_ok = (
                round(sum(generated_seconds) / len(generated_seconds), 6)
                if generated_seconds
                else None
            )
            summary_row = {
                "run_id": run_id,
                "benchmark_name": "RULER",
                "context_length_target": context_length,
                "subset": dataset,
                "prompt_mode": args.prompt_mode,
                "num_requested": len(positioned_rows),
                "num_attempted_this_process": attempted_this_process,
                "num_error_this_process": errors_this_process,
                "dataset_wall_time_sec_this_process": dataset_wall_time_sec,
                "avg_wall_sec_per_attempt_this_process": avg_wall_sec_per_attempt,
                "sum_generate_latency_sec_ok": round(sum(generated_seconds), 6),
                "avg_generate_sec_per_ok": avg_generate_sec_per_ok,
                **summarize_ruler(dataset_records, dataset),
            }
            all_summaries.append(summary_row)
            append_jsonl(output_dir / f"{run_id}.summary.jsonl", summary_row)
            print(f"[RULER FullKV] summary {json.dumps(summary_row, ensure_ascii=False)}")

    print(f"[RULER FullKV] wrote results under {output_dir / run_id}")
    if process_error_count:
        raise SystemExit(
            f"FullKV inference recorded {process_error_count} error row(s) in this process"
        )


if __name__ == "__main__":
    main()
