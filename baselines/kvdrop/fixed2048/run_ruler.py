#!/usr/bin/env python3
"""Isolated fixed-capacity entrypoint for the post-prefill KVDrop baseline."""

import argparse
import importlib.util
import random
import sys
from pathlib import Path
from typing import Dict, List, Tuple


FIXED_DIR = Path(__file__).resolve().parent
KVDROP_DIR = FIXED_DIR.parent
COMMON_DIR = KVDROP_DIR / "common"
if str(COMMON_DIR) not in sys.path:
    sys.path.insert(0, str(COMMON_DIR))

import drop_utils  # noqa: E402

_COMMON_SPEC = importlib.util.spec_from_file_location(
    "kvdrop_common_runner", COMMON_DIR / "runner.py"
)
if _COMMON_SPEC is None or _COMMON_SPEC.loader is None:
    raise ImportError("Unable to load the shared KVDrop runner")
common_runner = importlib.util.module_from_spec(_COMMON_SPEC)
_COMMON_SPEC.loader.exec_module(common_runner)

COMMON_PARSE_ARGS = common_runner.parse_args


def parse_fixed_args() -> argparse.Namespace:
    fixed_parser = argparse.ArgumentParser(add_help=False)
    fixed_parser.add_argument("--cache-capacity", type=int, default=2048)
    fixed_args, remaining = fixed_parser.parse_known_args()
    if fixed_args.cache_capacity != 2048:
        raise ValueError("The fixed2048 workspace requires --cache-capacity 2048")

    if "--output-dir" not in remaining:
        remaining.extend(
            ["--output-dir", "kvdrop/fixed2048/ruler_results/pred"]
        )
    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], *remaining]
        args = COMMON_PARSE_ARGS()
    finally:
        sys.argv = original_argv
    if args.drop_ratio is not None or args.drop_count is not None:
        raise ValueError("Fixed capacity is exclusive with --drop-ratio/--drop-count")
    args.cache_capacity = fixed_args.cache_capacity
    return args


def exact_random_window_keep_mask(
    *,
    total_tokens: int,
    cache_capacity: int,
    drop_window_size: int,
    drop_stride: int | None,
    drop_offset: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
    seed: int,
    salt: str,
) -> Tuple[List[bool], Dict[str, object]]:
    drop_utils.validate_drop_common(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    if cache_capacity <= 0:
        raise ValueError("cache_capacity must be positive")
    if drop_window_size <= 0:
        raise ValueError("drop_window_size must be positive")
    if drop_stride is not None and drop_stride <= 0:
        raise ValueError("drop_stride must be positive when provided")
    if drop_offset < 0:
        raise ValueError("drop_offset must be non-negative")

    head_end, tail_start = drop_utils.protected_span(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    protected_count = head_end + (total_tokens - tail_start)
    target_capacity = min(total_tokens, cache_capacity)
    if protected_count > target_capacity:
        raise ValueError(
            f"protected KV tokens ({protected_count}) exceed cache capacity "
            f"({target_capacity})"
        )
    requested_drop_count = total_tokens - target_capacity
    candidate_stride = drop_stride or drop_window_size
    starts = list(range(head_end + drop_offset, tail_start, candidate_stride))
    rng_seed = drop_utils.stable_seed(seed, salt)
    random.Random(rng_seed).shuffle(starts)

    dropped_indices: set[int] = set()
    dropped_spans: List[Tuple[int, int]] = []
    for start in starts:
        remaining = requested_drop_count - len(dropped_indices)
        if remaining <= 0:
            break
        end = min(start + min(drop_window_size, remaining), tail_start)
        span = set(range(start, end))
        if start >= end or dropped_indices.intersection(span):
            continue
        dropped_indices.update(span)
        dropped_spans.append((start, end))
    if len(dropped_indices) != requested_drop_count:
        raise ValueError(
            f"random-window grid can drop only {len(dropped_indices)} of "
            f"{requested_drop_count} requested tokens"
        )

    keep = [index not in dropped_indices for index in range(total_tokens)]
    metadata = drop_utils.drop_metadata(
        keep=keep,
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
        droppable_start=head_end,
        droppable_end=tail_start,
        drop_mode="random_window",
        extra={
            "budget_mode": "fixed_capacity",
            "cache_capacity_requested": cache_capacity,
            "cache_capacity_actual": sum(keep),
            "drop_ratio_requested": None,
            "drop_count_requested": None,
            "drop_count_target": requested_drop_count,
            "drop_window_size": drop_window_size,
            "drop_stride": drop_stride,
            "drop_window_candidate_stride": candidate_stride,
            "drop_offset": drop_offset,
            "drop_seed": seed,
            "drop_seed_effective": rng_seed,
            "drop_salt": salt,
            "random_windows_target": (
                (requested_drop_count + drop_window_size - 1) // drop_window_size
            ),
            "dropped_windows_count": len(dropped_spans),
            "dropped_windows_preview": [
                {"start": start, "end": end}
                for start, end in sorted(dropped_spans)[:8]
            ],
        },
    )
    return keep, metadata


def build_fixed_keep_mask(
    *,
    args: argparse.Namespace,
    total_tokens: int,
    case_name: str,
    context_length: int,
    protect_tail_tokens: int,
) -> Tuple[List[bool], Dict[str, object]]:
    if args.drop_mode != "random_window":
        raise ValueError("The fixed2048 protocol requires --drop-mode random_window")
    salt = common_runner.mask_salt(
        scope=args.random_mask_scope,
        case_name=case_name,
        context_length=context_length,
        total_tokens=total_tokens,
    )
    keep, metadata = exact_random_window_keep_mask(
        total_tokens=total_tokens,
        cache_capacity=args.cache_capacity,
        drop_window_size=int(args.drop_window_size),
        drop_stride=args.drop_stride,
        drop_offset=args.drop_offset,
        protect_head_tokens=args.protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
        seed=args.drop_seed,
        salt=salt,
    )
    metadata.update(
        {
            "random_mask_scope": args.random_mask_scope,
            "original_kv_tokens": metadata["original_input_tokens"],
            "kv_tokens_after_drop": metadata["tokens_after_drop"],
            "kept_kv_tokens": metadata["kept_tokens"],
            "dropped_kv_tokens": metadata["dropped_tokens"],
        }
    )
    return keep, metadata


def validate_fixed_args(args: argparse.Namespace) -> None:
    if args.cache_capacity != 2048:
        raise ValueError("The fixed2048 workspace requires cache capacity 2048")
    if args.drop_mode != "random_window":
        raise ValueError("The fixed2048 protocol requires random_window mode")
    if args.drop_window_size is None or args.drop_window_size <= 0:
        raise ValueError("random_window drop requires a positive window size")


def main() -> None:
    common_runner.parse_args = parse_fixed_args
    common_runner.validate_args = validate_fixed_args
    common_runner.build_keep_mask = build_fixed_keep_mask
    common_runner.main()


if __name__ == "__main__":
    main()
