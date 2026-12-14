from __future__ import annotations

import types
from typing import Any, Callable, Optional

import torch


def _rotate_half(x: torch.Tensor) -> torch.Tensor:
    first = x[..., : x.shape[-1] // 2]
    second = x[..., x.shape[-1] // 2 :]
    return torch.cat((-second, first), dim=-1)


def _apply_rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    cos = cos.unsqueeze(1)
    sin = sin.unsqueeze(1)
    return (x * cos) + (_rotate_half(x) * sin)


def _qwen3_pos_shift_attention_forward(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple[torch.Tensor, torch.Tensor],
    attention_mask: Optional[torch.Tensor],
    past_key_values: Optional[Any] = None,
    cache_position: Optional[torch.LongTensor] = None,
    **kwargs: Any,
) -> tuple[torch.Tensor, Optional[torch.Tensor]]:
    """Qwen3 attention with official StreamingLLM positional-shift semantics.

    Q is rotated at its current bounded-cache position.  K is normalized but
    stored unrotated in the Hugging Face cache.  For each attention operation,
    every cached K is freshly rotated according to its current cache slot.
    This mirrors the official Llama patch and avoids cumulative bf16
    re-rotation error after repeated evictions.
    """
    from transformers.models.qwen3.modeling_qwen3 import (
        ALL_ATTENTION_FUNCTIONS,
        eager_attention_forward,
    )

    input_shape = hidden_states.shape[:-1]
    hidden_shape = (*input_shape, -1, self.head_dim)

    query_states = self.q_norm(self.q_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    key_states = self.k_norm(self.k_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    value_states = self.v_proj(hidden_states).view(hidden_shape).transpose(1, 2)

    query_cos, query_sin = position_embeddings
    query_states = _apply_rope(query_states, query_cos, query_sin)

    if past_key_values is not None:
        cache_kwargs = {"cache_position": cache_position}
        key_states, value_states = past_key_values.update(
            key_states, value_states, self.layer_idx, cache_kwargs
        )

    key_positions = torch.arange(key_states.shape[-2], device=key_states.device).unsqueeze(0)
    key_cos, key_sin = self._streamingllm_rotary_emb(value_states, key_positions)
    rotated_key_states = _apply_rope(key_states, key_cos, key_sin)

    attention_interface: Callable = eager_attention_forward
    if self.config._attn_implementation != "eager":
        attention_interface = ALL_ATTENTION_FUNCTIONS[self.config._attn_implementation]

    attn_output, attn_weights = attention_interface(
        self,
        query_states,
        rotated_key_states,
        value_states,
        attention_mask,
        dropout=0.0 if not self.training else self.attention_dropout,
        scaling=self.scaling,
        sliding_window=self.sliding_window,
        **kwargs,
    )
    attn_output = attn_output.reshape(*input_shape, -1).contiguous()
    return self.o_proj(attn_output), attn_weights


def enable_qwen3_pos_shift_attention(model: torch.nn.Module) -> None:
    """Patch every Qwen3 attention layer to cache unrotated keys."""
    if getattr(model.config, "model_type", None) != "qwen3":
        raise ValueError(
            "StreamingLLM positional shift is implemented only for model_type=qwen3; "
            f"got {getattr(model.config, 'model_type', None)!r}"
        )
    if getattr(model.config, "rope_scaling", None):
        raise ValueError("Qwen3 positional shift currently requires rope_scaling=None")
    base_model = getattr(model, "model", None)
    rotary_emb = getattr(base_model, "rotary_emb", None)
    layers = getattr(base_model, "layers", None)
    if rotary_emb is None or layers is None:
        raise TypeError("Unsupported Qwen3 module layout: missing model.rotary_emb or model.layers")
    for layer in layers:
        attention = layer.self_attn
        if not hasattr(attention, "_streamingllm_original_forward"):
            object.__setattr__(attention, "_streamingllm_original_forward", attention.forward)
        # Keep a non-registered reference: the shared rotary module already
        # belongs to model.model and must not be duplicated in every layer's
        # module/state_dict tree.
        object.__setattr__(attention, "_streamingllm_rotary_emb", rotary_emb)
        attention.forward = types.MethodType(_qwen3_pos_shift_attention_forward, attention)
    model.config._streamingllm_pos_shift_enabled = True


def disable_qwen3_pos_shift_attention(model: torch.nn.Module) -> None:
    """Restore the model's standard Qwen3 attention for full prefill."""
    base_model = getattr(model, "model", None)
    layers = getattr(base_model, "layers", None)
    if layers is None:
        raise TypeError("Unsupported Qwen3 module layout: missing model.layers")
    for layer in layers:
        attention = layer.self_attn
        original = getattr(attention, "_streamingllm_original_forward", None)
        if original is not None:
            attention.forward = original
    model.config._streamingllm_pos_shift_enabled = False
