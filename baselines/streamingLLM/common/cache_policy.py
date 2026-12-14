from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Tuple

import torch


@dataclass(frozen=True)
class StreamingCachePlan:
    input_tokens: int
    capacity: int
    start_size: int
    recent_size: int
    compression_ratio_requested: float | None
    cache_capacity_requested: int | None

    @property
    def budget_mode(self) -> str:
        return "relative_compression" if self.compression_ratio_requested is not None else "fixed_capacity"

    @property
    def retention_ratio_requested(self) -> float | None:
        if self.compression_ratio_requested is None:
            return None
        return 1.0 - self.compression_ratio_requested

    @property
    def retention_ratio_actual(self) -> float:
        return self.capacity / self.input_tokens if self.input_tokens else 1.0

    @property
    def compression_ratio_actual(self) -> float:
        return 1.0 - self.retention_ratio_actual


def resolve_cache_plan(
    *,
    input_tokens: int,
    start_size: int,
    compression_ratio: float | None,
    cache_capacity: int | None,
) -> StreamingCachePlan:
    if input_tokens <= 0:
        raise ValueError("input_tokens must be positive")
    if start_size < 0:
        raise ValueError("start_size must be non-negative")
    if (compression_ratio is None) == (cache_capacity is None):
        raise ValueError("Provide exactly one of compression_ratio or cache_capacity")
    if compression_ratio is not None:
        if not 0.0 <= compression_ratio < 1.0:
            raise ValueError("compression_ratio must be in [0, 1)")
        capacity = max(1, int(input_tokens * (1.0 - compression_ratio)))
    else:
        assert cache_capacity is not None
        if cache_capacity <= 0:
            raise ValueError("cache_capacity must be positive")
        capacity = min(int(cache_capacity), input_tokens)
    if capacity <= start_size:
        raise ValueError(
            f"cache capacity {capacity} must exceed start_size={start_size} "
            "so at least one recent token can be retained"
        )
    return StreamingCachePlan(
        input_tokens=input_tokens,
        capacity=capacity,
        start_size=start_size,
        recent_size=capacity - start_size,
        compression_ratio_requested=compression_ratio,
        cache_capacity_requested=cache_capacity,
    )


def start_recent_indices(seq_len: int, capacity: int, start_size: int) -> list[int]:
    if seq_len < 0:
        raise ValueError("seq_len must be non-negative")
    if capacity <= start_size:
        raise ValueError("capacity must exceed start_size")
    if seq_len <= capacity:
        return list(range(seq_len))
    recent_size = capacity - start_size
    return [*range(start_size), *range(seq_len - recent_size, seq_len)]


def rotate_half(x: torch.Tensor) -> torch.Tensor:
    first, second = x.chunk(2, dim=-1)
    return torch.cat((-second, first), dim=-1)


def rerotate_selected_keys(
    keys: torch.Tensor,
    selected_positions: Iterable[int],
    *,
    rope_theta: float,
) -> torch.Tensor:
    """Select RoPE keys and move them from old to compact cache positions.

    Qwen3-4B uses standard full-dimensional RoPE with no rope_scaling. If a
    future model changes that contract this function must not be reused without
    implementing that model's rotary schedule.
    """
    selected_list = list(selected_positions)
    indices = torch.tensor(selected_list, dtype=torch.long, device=keys.device)
    selected = keys.index_select(-2, indices)
    head_dim = int(selected.shape[-1])
    if head_dim % 2:
        raise ValueError(f"RoPE head_dim must be even, got {head_dim}")
    new_positions = torch.arange(len(selected_list), device=keys.device)
    old_positions = indices
    delta = (new_positions - old_positions).to(torch.float32)
    inv_freq = 1.0 / (
        float(rope_theta)
        ** (torch.arange(0, head_dim, 2, device=keys.device, dtype=torch.float32) / head_dim)
    )
    freqs = torch.outer(delta, inv_freq)
    emb = torch.cat((freqs, freqs), dim=-1)
    cos = emb.cos().to(dtype=selected.dtype)[None, None, :, :]
    sin = emb.sin().to(dtype=selected.dtype)[None, None, :, :]
    return selected * cos + rotate_half(selected) * sin


def _cache_lists(cache: Any) -> Tuple[list[Any], list[Any]]:
    if hasattr(cache, "key_cache") and hasattr(cache, "value_cache"):
        return cache.key_cache, cache.value_cache
    if hasattr(cache, "layers"):
        keys = []
        values = []
        for layer in cache.layers:
            key = getattr(layer, "keys", getattr(layer, "key_cache", None))
            value = getattr(layer, "values", getattr(layer, "value_cache", None))
            keys.append(key)
            values.append(value)
        return keys, values
    raise TypeError(f"Unsupported Transformers cache type: {type(cache).__name__}")


def cache_length(cache: Any) -> int:
    if cache is None:
        return 0
    if hasattr(cache, "get_seq_length"):
        return int(cache.get_seq_length())
    keys, _ = _cache_lists(cache)
    return int(keys[0].shape[-2]) if keys and keys[0] is not None else 0


def compact_start_recent_cache(
    cache: Any,
    *,
    capacity: int,
    start_size: int,
    rope_theta: float,
    rerotate: bool,
) -> tuple[Any, dict[str, Any]]:
    seq_len = cache_length(cache)
    selected = start_recent_indices(seq_len, capacity, start_size)
    if len(selected) == seq_len:
        return cache, {
            "cache_length_before_eviction": seq_len,
            "cache_length_after_eviction": seq_len,
            "evicted_tokens": 0,
        }

    keys, values = _cache_lists(cache)
    index_by_device: dict[torch.device, torch.Tensor] = {}
    if hasattr(cache, "key_cache"):
        for layer_idx, (key, value) in enumerate(zip(keys, values)):
            if rerotate:
                new_key = rerotate_selected_keys(key, selected, rope_theta=rope_theta)
            else:
                index = index_by_device.setdefault(
                    key.device,
                    torch.tensor(selected, dtype=torch.long, device=key.device),
                )
                new_key = key.index_select(-2, index)
            index = index_by_device.setdefault(
                value.device,
                torch.tensor(selected, dtype=torch.long, device=value.device),
            )
            cache.key_cache[layer_idx] = new_key.contiguous()
            cache.value_cache[layer_idx] = value.index_select(-2, index).contiguous()
    else:
        for layer, key, value in zip(cache.layers, keys, values):
            if rerotate:
                new_key = rerotate_selected_keys(key, selected, rope_theta=rope_theta)
            else:
                index = torch.tensor(selected, dtype=torch.long, device=key.device)
                new_key = key.index_select(-2, index)
            value_index = torch.tensor(selected, dtype=torch.long, device=value.device)
            if hasattr(layer, "keys"):
                layer.keys = new_key.contiguous()
                layer.values = value.index_select(-2, value_index).contiguous()
            else:
                layer.key_cache = new_key.contiguous()
                layer.value_cache = value.index_select(-2, value_index).contiguous()

    if hasattr(cache, "_seen_tokens"):
        cache._seen_tokens = len(selected)
    return cache, {
        "cache_length_before_eviction": seq_len,
        "cache_length_after_eviction": len(selected),
        "evicted_tokens": seq_len - len(selected),
    }


def compact_rotated_cache_to_unrotated(
    cache: Any,
    *,
    capacity: int,
    start_size: int,
    rotary_emb: torch.nn.Module,
) -> tuple[Any, dict[str, Any]]:
    """Select sink+recent KV and undo absolute RoPE on retained keys once.

    Standard Qwen3 prefill caches normalized keys after absolute-position RoPE.
    PostPrefill uses this conversion exactly once, then the positional-shift
    attention path stores unrotated keys and applies RoPE from compact cache
    slots during bounded decode.
    """
    seq_len = cache_length(cache)
    selected = start_recent_indices(seq_len, capacity, start_size)
    keys, values = _cache_lists(cache)
    for layer_idx, (key, value) in enumerate(zip(keys, values)):
        indices = torch.tensor(selected, dtype=torch.long, device=key.device)
        selected_key = key.index_select(-2, indices)
        value_indices = indices.to(value.device)
        selected_value = value.index_select(-2, value_indices)
        position_ids = indices.unsqueeze(0)
        cos, sin = rotary_emb(selected_value, position_ids)
        cos = cos.unsqueeze(1)
        sin = sin.unsqueeze(1)
        unrotated_key = selected_key * cos - rotate_half(selected_key) * sin
        if hasattr(cache, "key_cache"):
            cache.key_cache[layer_idx] = unrotated_key.contiguous()
            cache.value_cache[layer_idx] = selected_value.contiguous()
        else:
            layer = cache.layers[layer_idx]
            if hasattr(layer, "keys"):
                layer.keys = unrotated_key.contiguous()
                layer.values = selected_value.contiguous()
            else:
                layer.key_cache = unrotated_key.contiguous()
                layer.value_cache = selected_value.contiguous()
    if hasattr(cache, "_seen_tokens"):
        cache._seen_tokens = len(selected)
    return cache, {
        "cache_length_before_eviction": seq_len,
        "cache_length_after_eviction": len(selected),
        "evicted_tokens": seq_len - len(selected),
        "key_conversion": "absolute_rotated_to_unrotated_once",
    }
