from __future__ import annotations

import types
from typing import Any, Optional

import torch

from quest.common.metadata import (
    QuestMetadata,
    exact_rerank_pages,
    gather_gqa_kv,
    grouped_mean_page_scores,
    grouped_quest_page_scores,
    select_quest_pages,
    selected_token_indices,
)
from quest.common.page_policy import quest_page_mask


def _cache_keys(cache: Any) -> list[torch.Tensor]:
    if hasattr(cache, "key_cache"):
        return cache.key_cache
    if hasattr(cache, "layers"):
        return [getattr(layer, "keys", getattr(layer, "key_cache", None)) for layer in cache.layers]
    raise TypeError(f"Unsupported Transformers cache type: {type(cache).__name__}")


def initialize_qwen3_quest_metadata(model: torch.nn.Module, cache: Any) -> int:
    """Build sidecar extrema once after dense prefill; return allocated bytes."""
    keys = _cache_keys(cache)
    total_bytes = 0
    for layer in model.model.layers:
        attn = layer.self_attn
        if attn.layer_idx < attn._quest_skip_layers:
            object.__setattr__(attn, "_quest_metadata", None)
            continue
        metadata = QuestMetadata.from_keys(
            keys[attn.layer_idx], attn._quest_page_size,
            maintain_mean=attn._quest_page_estimator == "mean",
        )
        object.__setattr__(attn, "_quest_metadata", metadata)
        total_bytes += (metadata.page_min.numel() * metadata.page_min.element_size() * 2)
        if metadata.page_mean is not None:
            total_bytes += metadata.page_mean.numel() * metadata.page_mean.element_size()
    return total_bytes


def qwen3_quest_metadata_bytes(model: torch.nn.Module) -> int:
    """Return the current sidecar min/max allocation across sparse layers."""
    total_bytes = 0
    for layer in model.model.layers:
        metadata: QuestMetadata | None = getattr(layer.self_attn, "_quest_metadata", None)
        if metadata is not None:
            total_bytes += metadata.page_min.numel() * metadata.page_min.element_size()
            total_bytes += metadata.page_max.numel() * metadata.page_max.element_size()
            if metadata.page_mean is not None:
                total_bytes += metadata.page_mean.numel() * metadata.page_mean.element_size()
    return total_bytes


def _metadata_gather_attention(
    self: torch.nn.Module,
    query: torch.Tensor,
    keys: torch.Tensor,
    values: torch.Tensor,
    new_key: torch.Tensor,
    attention_mask: Optional[torch.Tensor],
) -> tuple[torch.Tensor, torch.Tensor]:
    metadata: QuestMetadata | None = getattr(self, "_quest_metadata", None)
    if metadata is None:
        raise RuntimeError("Quest metadata must be initialized after dense prefill")
    metadata.append(new_key)
    if metadata.sequence_length != keys.shape[-2]:
        raise RuntimeError("Quest metadata and KV cache sequence lengths diverged")
    if self._quest_page_estimator in {"quest_extrema", "extrema_exact_rerank"}:
        page_scores = grouped_quest_page_scores(query, metadata)
    elif self._quest_page_estimator == "mean":
        page_scores = grouped_mean_page_scores(query, metadata)
    else:
        raise ValueError(f"Unknown Quest page estimator: {self._quest_page_estimator}")
    if self._quest_page_estimator == "extrema_exact_rerank":
        candidate_pages = select_quest_pages(
            page_scores, self._quest_page_budget * self._quest_recall_multiplier,
            min_pages=self._quest_min_pages, always_keep_last_page=True,
        )
        selected_pages = exact_rerank_pages(
            query, keys, candidate_pages, self._quest_page_size,
            self._quest_page_budget, min_pages=self._quest_min_pages,
            always_keep_last_page=True,
        )
    else:
        selected_pages = select_quest_pages(
            page_scores, self._quest_page_budget,
            min_pages=self._quest_min_pages, always_keep_last_page=True,
        )
    indices, valid = selected_token_indices(selected_pages, self._quest_page_size, keys.shape[-2])
    selected_keys = gather_gqa_kv(keys, indices)
    selected_values = gather_gqa_kv(values, indices)
    scores = torch.matmul(query, selected_keys.transpose(-2, -1)) * self.scaling
    scores.masked_fill_(~valid.unsqueeze(-2), torch.finfo(scores.dtype).min)
    if attention_mask is not None:
        if attention_mask.ndim == 4:
            source_mask = attention_mask.expand(-1, query.shape[1], -1, -1)
            scores = scores + torch.gather(source_mask, -1, indices.unsqueeze(-2))
        elif attention_mask.ndim == 2:
            source_mask = attention_mask[:, None, None, :].expand(-1, query.shape[1], -1, -1)
            selected_mask = torch.gather(source_mask, -1, indices.unsqueeze(-2))
            scores.masked_fill_(selected_mask == 0, torch.finfo(scores.dtype).min)
        else:
            raise ValueError(f"Unsupported attention mask rank: {attention_mask.ndim}")
    weights = torch.softmax(scores, dim=-1, dtype=torch.float32).to(query.dtype)
    self._quest_last_selected_pages = selected_pages.detach()
    return torch.matmul(weights, selected_values), weights


def _reference_mask_attention(
    self: torch.nn.Module,
    query: torch.Tensor,
    keys: torch.Tensor,
    values: torch.Tensor,
    attention_mask: Optional[torch.Tensor],
) -> tuple[torch.Tensor, torch.Tensor]:
    from transformers.models.qwen3.modeling_qwen3 import repeat_kv

    keys = repeat_kv(keys, self.num_key_value_groups)
    values = repeat_kv(values, self.num_key_value_groups)
    scores = torch.matmul(query, keys.transpose(-2, -1)) * self.scaling
    keep, selected = quest_page_mask(
        query, keys, self._quest_page_size, self._quest_page_budget,
        min_pages=self._quest_min_pages, always_keep_last_page=True,
    )
    scores.masked_fill_(~keep, torch.finfo(scores.dtype).min)
    if attention_mask is not None:
        scores = scores + attention_mask[..., : scores.shape[-1]]
    weights = torch.softmax(scores, dim=-1, dtype=torch.float32).to(query.dtype)
    self._quest_last_selected_pages = selected.detach()
    return torch.matmul(weights, values), weights


def _quest_qwen3_forward(
    self: torch.nn.Module,
    hidden_states: torch.Tensor,
    position_embeddings: tuple[torch.Tensor, torch.Tensor],
    attention_mask: Optional[torch.Tensor],
    past_key_values: Optional[Any] = None,
    cache_position: Optional[torch.LongTensor] = None,
    **kwargs: Any,
) -> tuple[torch.Tensor, Optional[torch.Tensor]]:
    from transformers.models.qwen3.modeling_qwen3 import apply_rotary_pos_emb

    if hidden_states.shape[-2] > 1 or self.layer_idx < self._quest_skip_layers:
        return self._quest_original_forward(
            hidden_states=hidden_states, position_embeddings=position_embeddings,
            attention_mask=attention_mask, past_key_values=past_key_values,
            cache_position=cache_position, **kwargs,
        )
    input_shape = hidden_states.shape[:-1]
    hidden_shape = (*input_shape, -1, self.head_dim)
    query = self.q_norm(self.q_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    new_key = self.k_norm(self.k_proj(hidden_states).view(hidden_shape)).transpose(1, 2)
    value = self.v_proj(hidden_states).view(hidden_shape).transpose(1, 2)
    cos, sin = position_embeddings
    query, new_key = apply_rotary_pos_emb(query, new_key, cos, sin)
    keys, values = new_key, value
    if past_key_values is not None:
        keys, values = past_key_values.update(
            new_key, value, self.layer_idx, {"cache_position": cache_position}
        )
    if self._quest_backend == "metadata_gather":
        output, weights = _metadata_gather_attention(
            self, query, keys, values, new_key, attention_mask
        )
    elif self._quest_backend == "reference_mask":
        output, weights = _reference_mask_attention(self, query, keys, values, attention_mask)
    else:
        raise ValueError(f"Unknown Quest backend: {self._quest_backend}")
    output = output.transpose(1, 2).reshape(*input_shape, -1).contiguous()
    return self.o_proj(output), weights if kwargs.get("output_attentions", False) else None


def enable_qwen3_quest_attention(
    model: torch.nn.Module,
    *,
    page_size: int,
    page_budget: int,
    skip_layers: int = 2,
    min_pages: int = 3,
    backend: str = "metadata_gather",
    page_estimator: str = "quest_extrema",
    recall_multiplier: int = 1,
) -> None:
    if backend not in {"metadata_gather", "reference_mask"}:
        raise ValueError("backend must be metadata_gather or reference_mask")
    if page_estimator not in {"quest_extrema", "mean", "extrema_exact_rerank"}:
        raise ValueError("unsupported page_estimator")
    if recall_multiplier <= 0:
        raise ValueError("recall_multiplier must be positive")
    if page_estimator == "extrema_exact_rerank" and recall_multiplier <= 1:
        raise ValueError("exact reranking requires recall_multiplier > 1")
    if page_estimator != "extrema_exact_rerank" and recall_multiplier != 1:
        raise ValueError("recall_multiplier applies only to exact reranking")
    if backend == "reference_mask" and page_estimator != "quest_extrema":
        raise ValueError("reference_mask supports only quest_extrema")
    if getattr(model.config, "model_type", None) != "qwen3":
        raise ValueError("Quest simulation currently supports model_type=qwen3 only")
    layers = getattr(getattr(model, "model", None), "layers", None)
    if layers is None:
        raise TypeError("Unsupported Qwen3 layout: missing model.layers")
    for layer in layers:
        attn = layer.self_attn
        if not hasattr(attn, "_quest_original_forward"):
            object.__setattr__(attn, "_quest_original_forward", attn.forward)
        attn._quest_page_size = page_size
        attn._quest_page_budget = page_budget
        attn._quest_skip_layers = skip_layers
        attn._quest_min_pages = min_pages
        attn._quest_backend = backend
        attn._quest_page_estimator = page_estimator
        attn._quest_recall_multiplier = recall_multiplier
        object.__setattr__(attn, "_quest_metadata", None)
        attn.forward = types.MethodType(_quest_qwen3_forward, attn)
    model.config._quest_simulation_enabled = True
