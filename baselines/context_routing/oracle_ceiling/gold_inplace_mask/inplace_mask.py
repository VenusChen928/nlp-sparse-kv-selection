"""Decode-time gold visibility over a densely prefilled KV cache."""

from __future__ import annotations

import types
from typing import Any, Optional

import torch


class InplaceGoldMask:
    """State shared by all attention layers for one model instance."""

    def __init__(self) -> None:
        self.enabled = False
        self.prompt_len = 0
        self._prompt_additive: Optional[torch.Tensor] = None

    def set_visibility(
        self,
        visible_prompt: torch.Tensor,
        *,
        device: torch.device,
        dtype: torch.dtype,
    ) -> None:
        if visible_prompt.ndim != 1 or visible_prompt.dtype != torch.bool:
            raise TypeError("visible_prompt must be a one-dimensional bool tensor")
        self.prompt_len = int(visible_prompt.numel())
        additive = torch.zeros(self.prompt_len, device=device, dtype=dtype)
        additive[~visible_prompt.to(device)] = torch.finfo(dtype).min
        self._prompt_additive = additive
        self.enabled = True

    def disable(self) -> None:
        self.enabled = False

    def additive_mask(
        self,
        kv_len: int,
        *,
        device: torch.device,
        dtype: torch.dtype,
    ) -> torch.Tensor:
        if self._prompt_additive is None:
            raise RuntimeError("set_visibility must be called before masked decode")
        prompt = self._prompt_additive.to(device=device, dtype=dtype)
        if kv_len <= self.prompt_len:
            mask = prompt[:kv_len]
        else:
            generated = torch.zeros(kv_len - self.prompt_len, device=device, dtype=dtype)
            mask = torch.cat((prompt, generated))
        return mask.view(1, 1, 1, kv_len)


def _masked_attention_forward(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple,
    attention_mask: Optional[torch.Tensor],
    past_key_values: Optional[Any] = None,
    cache_position: Optional[torch.LongTensor] = None,
    **kwargs: Any,
):
    controller: InplaceGoldMask = self._reliable_gold_mask
    q_len = int(hidden_states.shape[-2])
    if not controller.enabled or q_len > 1:
        return self._reliable_original_forward(
            hidden_states=hidden_states,
            position_embeddings=position_embeddings,
            attention_mask=attention_mask,
            past_key_values=past_key_values,
            cache_position=cache_position,
            **kwargs,
        )
    if cache_position is None or cache_position.numel() != 1:
        raise RuntimeError("masked decode requires a one-token cache_position")
    kv_len = int(cache_position[-1]) + 1
    gold_mask = controller.additive_mask(
        kv_len, device=hidden_states.device, dtype=hidden_states.dtype
    )
    if attention_mask is not None:
        native = attention_mask[..., :kv_len]
        if torch.is_floating_point(native):
            gold_mask = gold_mask + native
        elif native.dtype == torch.bool:
            gold_mask = gold_mask.masked_fill(~native, torch.finfo(gold_mask.dtype).min)
        else:
            raise TypeError(f"cannot combine gold mask with {native.dtype} attention mask")
    return self._reliable_original_forward(
        hidden_states=hidden_states,
        position_embeddings=position_embeddings,
        attention_mask=gold_mask,
        past_key_values=past_key_values,
        cache_position=cache_position,
        **kwargs,
    )


def enable_inplace_gold_mask(model: torch.nn.Module) -> InplaceGoldMask:
    """Patch only decode attention; dense prefill remains the native forward."""
    model_type = getattr(model.config, "model_type", None)
    if model_type not in {"qwen3", "llama"}:
        raise ValueError(f"in-place gold mask supports qwen3/llama, got {model_type!r}")
    layers = getattr(getattr(model, "model", None), "layers", None)
    if layers is None:
        raise TypeError("unsupported model layout: missing model.layers")
    controller = InplaceGoldMask()
    for layer in layers:
        attention = layer.self_attn
        if getattr(attention, "sliding_window", None) is not None:
            raise ValueError("in-place gold mask requires full attention")
        if hasattr(attention, "_reliable_original_forward"):
            raise RuntimeError("in-place gold mask was enabled more than once")
        object.__setattr__(attention, "_reliable_original_forward", attention.forward)
        object.__setattr__(attention, "_reliable_gold_mask", controller)
        attention.forward = types.MethodType(_masked_attention_forward, attention)
    return controller
