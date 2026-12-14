import hashlib
import random
from typing import Dict, List, Optional, Tuple


def stable_seed(base_seed: int, salt: str) -> int:
    digest = hashlib.sha256(salt.encode("utf-8")).digest()
    salt_int = int.from_bytes(digest[:8], byteorder="big", signed=False)
    return (int(base_seed) + salt_int) % (2**32)


def validate_drop_common(
    *,
    total_tokens: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
) -> None:
    if total_tokens < 0:
        raise ValueError("total_tokens must be non-negative")
    if protect_head_tokens < 0 or protect_tail_tokens < 0:
        raise ValueError("protected token counts must be non-negative")


def protected_span(
    *,
    total_tokens: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
) -> Tuple[int, int]:
    validate_drop_common(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    head_end = min(protect_head_tokens, total_tokens)
    tail_start = max(head_end, total_tokens - protect_tail_tokens)
    return head_end, tail_start


def validate_window_drop_args(
    *,
    drop_window_size: int,
    drop_stride: int,
    drop_offset: int,
) -> None:
    if drop_window_size <= 0:
        raise ValueError("drop_window_size must be positive")
    if drop_stride <= 0:
        raise ValueError("drop_stride must be positive")
    if drop_offset < 0:
        raise ValueError("drop_offset must be non-negative")


def periodic_window_keep_mask(
    *,
    total_tokens: int,
    drop_window_size: int,
    drop_stride: int,
    drop_offset: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
) -> Tuple[List[bool], Dict[str, object]]:
    validate_drop_common(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    validate_window_drop_args(
        drop_window_size=drop_window_size,
        drop_stride=drop_stride,
        drop_offset=drop_offset,
    )

    head_end, tail_start = protected_span(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    keep = [True] * total_tokens
    dropped_spans: List[Tuple[int, int]] = []

    start = head_end + drop_offset
    while start < tail_start:
        end = min(start + drop_window_size, tail_start)
        if start < end:
            for index in range(start, end):
                keep[index] = False
            dropped_spans.append((start, end))
        start += drop_stride

    metadata = drop_metadata(
        keep=keep,
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
        droppable_start=head_end,
        droppable_end=tail_start,
        drop_mode="window",
        extra={
            "drop_window_size": drop_window_size,
            "drop_stride": drop_stride,
            "drop_offset": drop_offset,
            "dropped_windows_count": len(dropped_spans),
            "dropped_windows_preview": [
                {"start": start, "end": end} for start, end in dropped_spans[:8]
            ],
        },
    )
    return keep, metadata


def random_window_keep_mask(
    *,
    total_tokens: int,
    drop_ratio: Optional[float],
    drop_count: Optional[int],
    drop_window_size: int,
    drop_stride: Optional[int],
    drop_offset: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
    seed: int,
    salt: str,
) -> Tuple[List[bool], Dict[str, object]]:
    validate_drop_common(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    if drop_window_size <= 0:
        raise ValueError("drop_window_size must be positive")
    if drop_stride is not None and drop_stride <= 0:
        raise ValueError("drop_stride must be positive when provided")
    if drop_offset < 0:
        raise ValueError("drop_offset must be non-negative")
    if drop_count is None and drop_ratio is None:
        raise ValueError("Provide either drop_count or drop_ratio for random_window drop")
    if drop_count is not None and drop_count < 0:
        raise ValueError("drop_count must be non-negative")
    if drop_ratio is not None and not 0.0 <= drop_ratio <= 1.0:
        raise ValueError("drop_ratio must be in [0, 1]")

    head_end, tail_start = protected_span(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    droppable_count = max(tail_start - head_end, 0)
    if drop_count is None:
        requested_drop_count = int(round(droppable_count * float(drop_ratio)))
    else:
        requested_drop_count = int(drop_count)
    requested_drop_count = min(requested_drop_count, droppable_count)

    candidate_stride = drop_stride or drop_window_size
    starts = list(range(head_end + drop_offset, tail_start, candidate_stride))
    rng_seed = stable_seed(seed, salt)
    rng = random.Random(rng_seed)
    rng.shuffle(starts)

    target_windows = (
        (requested_drop_count + drop_window_size - 1) // drop_window_size
        if requested_drop_count > 0
        else 0
    )
    dropped_indices = set()
    dropped_spans: List[Tuple[int, int]] = []
    for start in starts:
        if len(dropped_spans) >= target_windows:
            break
        end = min(start + drop_window_size, tail_start)
        if start >= end:
            continue
        span_indices = set(range(start, end))
        if dropped_indices.intersection(span_indices):
            continue
        dropped_indices.update(span_indices)
        dropped_spans.append((start, end))

    keep = [index not in dropped_indices for index in range(total_tokens)]
    metadata = drop_metadata(
        keep=keep,
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
        droppable_start=head_end,
        droppable_end=tail_start,
        drop_mode="random_window",
        extra={
            "drop_ratio_requested": drop_ratio,
            "drop_count_requested": drop_count,
            "drop_count_target": requested_drop_count,
            "drop_window_size": drop_window_size,
            "drop_stride": drop_stride,
            "drop_window_candidate_stride": candidate_stride,
            "drop_offset": drop_offset,
            "drop_seed": seed,
            "drop_seed_effective": rng_seed,
            "drop_salt": salt,
            "random_windows_target": target_windows,
            "dropped_windows_count": len(dropped_spans),
            "dropped_windows_preview": [
                {"start": start, "end": end} for start, end in sorted(dropped_spans)[:8]
            ],
        },
    )
    return keep, metadata


def random_keep_mask(
    *,
    total_tokens: int,
    drop_ratio: Optional[float],
    drop_count: Optional[int],
    protect_head_tokens: int,
    protect_tail_tokens: int,
    seed: int,
    salt: str,
) -> Tuple[List[bool], Dict[str, object]]:
    validate_drop_common(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    if drop_count is None and drop_ratio is None:
        raise ValueError("Provide either drop_count or drop_ratio for random drop")
    if drop_count is not None and drop_count < 0:
        raise ValueError("drop_count must be non-negative")
    if drop_ratio is not None and not 0.0 <= drop_ratio <= 1.0:
        raise ValueError("drop_ratio must be in [0, 1]")

    head_end, tail_start = protected_span(
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
    )
    droppable_indices = list(range(head_end, tail_start))
    droppable_count = len(droppable_indices)
    if drop_count is None:
        requested_drop_count = int(round(droppable_count * float(drop_ratio)))
    else:
        requested_drop_count = int(drop_count)
    requested_drop_count = min(requested_drop_count, droppable_count)

    rng_seed = stable_seed(seed, salt)
    rng = random.Random(rng_seed)
    dropped_indices = set(rng.sample(droppable_indices, requested_drop_count))
    keep = [index not in dropped_indices for index in range(total_tokens)]

    metadata = drop_metadata(
        keep=keep,
        total_tokens=total_tokens,
        protect_head_tokens=protect_head_tokens,
        protect_tail_tokens=protect_tail_tokens,
        droppable_start=head_end,
        droppable_end=tail_start,
        drop_mode="random",
        extra={
            "drop_ratio_requested": drop_ratio,
            "drop_count_requested": drop_count,
            "drop_seed": seed,
            "drop_seed_effective": rng_seed,
            "drop_salt": salt,
            "dropped_indices_preview": sorted(dropped_indices)[:16],
        },
    )
    return keep, metadata


def drop_metadata(
    *,
    keep: List[bool],
    total_tokens: int,
    protect_head_tokens: int,
    protect_tail_tokens: int,
    droppable_start: int,
    droppable_end: int,
    drop_mode: str,
    extra: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    kept_tokens = sum(1 for flag in keep if flag)
    dropped_tokens = total_tokens - kept_tokens
    metadata: Dict[str, object] = {
        "drop_mode": drop_mode,
        "protect_head_tokens": protect_head_tokens,
        "protect_tail_tokens": protect_tail_tokens,
        "original_input_tokens": total_tokens,
        "tokens_after_drop": kept_tokens,
        "kept_tokens": kept_tokens,
        "dropped_tokens": dropped_tokens,
        "drop_ratio_actual": round(dropped_tokens / total_tokens, 6)
        if total_tokens
        else 0.0,
        "droppable_start_token": droppable_start,
        "droppable_end_token": droppable_end,
    }
    if extra:
        metadata.update(extra)
    return metadata
