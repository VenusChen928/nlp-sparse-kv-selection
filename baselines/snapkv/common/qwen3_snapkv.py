from __future__ import annotations

import types
from typing import Any, Optional

import torch

from snapkv.common.policy import (
    compress_prompt_kv,
    pooled_votes,
    select_snapkv_indices,
    snapkv_attention_votes,
)


def _cache_layer(cache: Any, layer_idx: int) -> tuple[torch.Tensor, torch.Tensor]:
    if hasattr(cache, "key_cache") and hasattr(cache, "value_cache"):
        return cache.key_cache[layer_idx], cache.value_cache[layer_idx]
    if hasattr(cache, "layers"):
        layer = cache.layers[layer_idx]
        keys = getattr(layer, "keys", getattr(layer, "key_cache", None))
        values = getattr(layer, "values", getattr(layer, "value_cache", None))
        if keys is not None and values is not None:
            return keys, values
    raise TypeError(f"Unsupported Transformers cache type: {type(cache).__name__}")


def _set_cache_layer(cache: Any, layer_idx: int, keys: torch.Tensor, values: torch.Tensor) -> None:
    if hasattr(cache, "key_cache") and hasattr(cache, "value_cache"):
        cache.key_cache[layer_idx] = keys
        cache.value_cache[layer_idx] = values
        return
    if hasattr(cache, "layers"):
        layer = cache.layers[layer_idx]
        if hasattr(layer, "keys") and hasattr(layer, "values"):
            layer.keys, layer.values = keys, values
            return
        if hasattr(layer, "key_cache") and hasattr(layer, "value_cache"):
            layer.key_cache, layer.value_cache = keys, values
            return
    raise TypeError(f"Unsupported Transformers cache type: {type(cache).__name__}")


def _repeat_kv(states: torch.Tensor, groups: int) -> torch.Tensor:
    batch, kv_heads, length, head_dim = states.shape
    if groups == 1:
        return states
    return (
        states[:, :, None, :, :]
        .expand(batch, kv_heads, groups, length, head_dim)
        .reshape(batch, kv_heads * groups, length, head_dim)
    )


def _compress_prefill_cache(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple[torch.Tensor, torch.Tensor],
    cache: Any,
) -> None:
    from transformers.models.qwen3.modeling_qwen3 import apply_rotary_pos_emb

    keys, values = _cache_layer(cache, self.layer_idx)
    prompt_length = int(keys.shape[-2])
    keys = _repeat_kv(keys, self.num_key_value_groups)
    values = _repeat_kv(values, self.num_key_value_groups)
    compressed = prompt_length >= self._snapkv_max_capacity_prompt
    selected_indices: torch.Tensor | None = None
    if compressed:
        input_shape = hidden_states.shape[:-1]
        hidden_shape = (*input_shape, -1, self.head_dim)
        query = self.q_norm(self.q_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
        raw_key = self.k_norm(self.k_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
        cos, sin = position_embeddings
        query, _ = apply_rotary_pos_emb(query, raw_key, cos, sin)
        votes = snapkv_attention_votes(query, keys, self._snapkv_window_size)
        votes = pooled_votes(votes, self._snapkv_kernel_size, self._snapkv_pooling)
        selected_indices = select_snapkv_indices(
            votes, self._snapkv_max_capacity_prompt - self._snapkv_window_size
        )
        keys, values = compress_prompt_kv(
            keys, values, selected_indices, self._snapkv_window_size
        )
    _set_cache_layer(cache, self.layer_idx, keys, values)
    self._snapkv_last_prompt_length = prompt_length
    self._snapkv_last_cache_length = int(keys.shape[-2])
    self._snapkv_last_compressed = compressed
    self._snapkv_last_selected_indices = (
        selected_indices.detach() if selected_indices is not None else None
    )


def _snapkv_decode_attention(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple[torch.Tensor, torch.Tensor],
    attention_mask: Optional[torch.Tensor],
    past_key_values: Any,
    cache_position: Optional[torch.LongTensor],
    output_attentions: bool,
) -> tuple[torch.Tensor, Optional[torch.Tensor]]:
    from transformers.models.qwen3.modeling_qwen3 import apply_rotary_pos_emb

    input_shape = hidden_states.shape[:-1]
    hidden_shape = (*input_shape, -1, self.head_dim)
    query = self.q_norm(self.q_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    new_key = self.k_norm(self.k_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    new_value = self.v_proj(hidden_states).view(hidden_shape).transpose(1, 2)
    cos, sin = position_embeddings
    query, new_key = apply_rotary_pos_emb(query, new_key, cos, sin)
    new_key = _repeat_kv(new_key, self.num_key_value_groups)
    new_value = _repeat_kv(new_value, self.num_key_value_groups)
    keys, values = past_key_values.update(
        new_key, new_value, self.layer_idx, {"cache_position": cache_position}
    )
    scores = torch.matmul(query, keys.transpose(-2, -1)) * self.scaling
    if attention_mask is not None:
        if attention_mask.ndim == 4:
            scores = scores + attention_mask[..., : scores.shape[-1]]
        elif attention_mask.ndim == 2:
            scores.masked_fill_(attention_mask[:, None, None, : scores.shape[-1]] == 0,
                                torch.finfo(scores.dtype).min)
        else:
            raise ValueError(f"Unsupported attention mask rank: {attention_mask.ndim}")
    weights = torch.softmax(scores, dim=-1, dtype=torch.float32).to(query.dtype)
    output = torch.matmul(weights, values)
    output = output.transpose(1, 2).reshape(*input_shape, -1).contiguous()
    return self.o_proj(output), weights if output_attentions else None


def _snapkv_qwen3_forward(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple[torch.Tensor, torch.Tensor],
    attention_mask: Optional[torch.Tensor],
    past_key_values: Optional[Any] = None,
    cache_position: Optional[torch.LongTensor] = None,
    **kwargs: Any,
) -> tuple[torch.Tensor, Optional[torch.Tensor]]:
    q_len = int(hidden_states.shape[-2])
    if q_len > 1:
        result = self._snapkv_original_forward(
            hidden_states=hidden_states,
            position_embeddings=position_embeddings,
            attention_mask=attention_mask,
            past_key_values=past_key_values,
            cache_position=cache_position,
            **kwargs,
        )
        if past_key_values is None:
            raise RuntimeError("SnapKV prefill requires use_cache=True")
        _compress_prefill_cache(self, hidden_states, position_embeddings, past_key_values)
        return result
    if past_key_values is None:
        return self._snapkv_original_forward(
            hidden_states=hidden_states,
            position_embeddings=position_embeddings,
            attention_mask=attention_mask,
            past_key_values=past_key_values,
            cache_position=cache_position,
            **kwargs,
        )
    return _snapkv_decode_attention(
        self, hidden_states, position_embeddings, attention_mask, past_key_values,
        cache_position, bool(kwargs.get("output_attentions", False)),
    )


def enable_qwen3_snapkv_attention(
    model: torch.nn.Module,
    *,
    max_capacity_prompt: int,
    window_size: int = 32,
    kernel_size: int = 5,
    pooling: str = "avgpool",
) -> None:
    if getattr(model.config, "model_type", None) != "qwen3":
        raise ValueError("SnapKV simulation currently supports model_type=qwen3 only")
    if max_capacity_prompt <= window_size:
        raise ValueError("max_capacity_prompt must be larger than window_size")
    if kernel_size <= 0 or kernel_size % 2 == 0:
        raise ValueError("kernel_size must be a positive odd integer")
    if pooling not in {"avgpool", "maxpool"}:
        raise ValueError("pooling must be avgpool or maxpool")
    layers = getattr(getattr(model, "model", None), "layers", None)
    if layers is None:
        raise TypeError("Unsupported Qwen3 layout: missing model.layers")
    for layer in layers:
        attn = layer.self_attn
        if not hasattr(attn, "_snapkv_original_forward"):
            object.__setattr__(attn, "_snapkv_original_forward", attn.forward)
        attn._snapkv_max_capacity_prompt = max_capacity_prompt
        attn._snapkv_window_size = window_size
        attn._snapkv_kernel_size = kernel_size
        attn._snapkv_pooling = pooling
        attn._snapkv_last_selected_indices = None
        attn.forward = types.MethodType(_snapkv_qwen3_forward, attn)
    model.config._snapkv_simulation_enabled = True


def snapkv_cache_lengths(cache: Any) -> list[int]:
    lengths = []
    if hasattr(cache, "key_cache"):
        return [int(keys.shape[-2]) for keys in cache.key_cache]
    if hasattr(cache, "layers"):
        for index in range(len(cache.layers)):
            lengths.append(int(_cache_layer(cache, index)[0].shape[-2]))
        return lengths
    raise TypeError(f"Unsupported Transformers cache type: {type(cache).__name__}")
