from __future__ import annotations

from dataclasses import dataclass
import math

import torch
import torch.nn.functional as F


@dataclass(frozen=True)
class SnapKVPlan:
    input_tokens: int
    max_capacity_prompt: int
    window_size: int
    prefix_capacity: int
    kernel_size: int
    pooling: str
    budget_mode: str
    token_budget_requested: int | None
    retention_ratio_requested: float | None

    @property
    def cache_capacity_actual(self) -> int:
        return min(self.input_tokens, self.max_capacity_prompt)


def resolve_snapkv_plan(
    input_tokens: int,
    *,
    window_size: int = 32,
    kernel_size: int = 5,
    pooling: str = "avgpool",
    token_budget: int | None = None,
    retention_ratio: float | None = None,
) -> SnapKVPlan:
    if input_tokens <= 0 or window_size <= 0 or kernel_size <= 0:
        raise ValueError("input_tokens, window_size, and kernel_size must be positive")
    if kernel_size % 2 == 0:
        raise ValueError("kernel_size must be odd so pooling preserves prefix length")
    if pooling not in {"avgpool", "maxpool"}:
        raise ValueError("pooling must be avgpool or maxpool")
    if (token_budget is None) == (retention_ratio is None):
        raise ValueError("set exactly one of token_budget or retention_ratio")
    if retention_ratio is not None:
        if not 0 < retention_ratio <= 1:
            raise ValueError("retention_ratio must be in (0, 1]")
        capacity = max(window_size + 1, math.floor(input_tokens * retention_ratio))
        mode = "relative_retention"
    else:
        assert token_budget is not None
        if token_budget <= window_size:
            raise ValueError("token_budget must be larger than window_size")
        capacity = token_budget
        mode = "fixed_token_budget"
    return SnapKVPlan(
        input_tokens=input_tokens,
        max_capacity_prompt=capacity,
        window_size=window_size,
        prefix_capacity=capacity - window_size,
        kernel_size=kernel_size,
        pooling=pooling,
        budget_mode=mode,
        token_budget_requested=token_budget,
        retention_ratio_requested=retention_ratio,
    )


def snapkv_attention_votes(
    query_states: torch.Tensor,
    key_states: torch.Tensor,
    window_size: int,
) -> torch.Tensor:
    """Return official per-head prefix votes for Q/K shaped [B,H,T,D]."""
    if query_states.ndim != 4 or key_states.ndim != 4:
        raise ValueError("query_states and key_states must have shape [B,H,T,D]")
    if query_states.shape != key_states.shape:
        raise ValueError("repeat GQA keys to query heads before voting")
    if not 0 < window_size < query_states.shape[-2]:
        raise ValueError("window_size must be smaller than sequence length")
    q = query_states[..., -window_size:, :]
    scores = torch.matmul(q, key_states.transpose(-2, -1)) / math.sqrt(q.shape[-1])
    # Observation queries may only attend to prompt positions at or before them.
    causal = torch.triu(
        torch.ones(window_size, window_size, dtype=torch.bool, device=scores.device), diagonal=1
    )
    scores[..., -window_size:].masked_fill_(causal, torch.finfo(scores.dtype).min)
    weights = torch.softmax(scores, dim=-1, dtype=torch.float32).to(query_states.dtype)
    return weights[..., :-window_size].sum(dim=-2)


def pooled_votes(votes: torch.Tensor, kernel_size: int, pooling: str = "avgpool") -> torch.Tensor:
    if kernel_size <= 0 or kernel_size % 2 == 0:
        raise ValueError("kernel_size must be a positive odd integer")
    if pooling == "avgpool":
        return F.avg_pool1d(votes, kernel_size, stride=1, padding=kernel_size // 2)
    if pooling == "maxpool":
        return F.max_pool1d(votes, kernel_size, stride=1, padding=kernel_size // 2)
    raise ValueError("pooling must be avgpool or maxpool")


def select_snapkv_indices(votes: torch.Tensor, prefix_capacity: int) -> torch.Tensor:
    if prefix_capacity < 0:
        raise ValueError("prefix_capacity must be non-negative")
    k = min(prefix_capacity, votes.shape[-1])
    return votes.topk(k, dim=-1).indices


def compress_prompt_kv(
    key_states: torch.Tensor,
    value_states: torch.Tensor,
    indices: torch.Tensor,
    window_size: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Gather per-head prefix choices and concatenate the intact observation window."""
    if key_states.shape != value_states.shape or key_states.ndim != 4:
        raise ValueError("K and V must have equal [B,H,T,D] shapes")
    gather_index = indices.unsqueeze(-1).expand(*indices.shape, key_states.shape[-1])
    prefix_k = key_states[..., :-window_size, :].gather(-2, gather_index)
    prefix_v = value_states[..., :-window_size, :].gather(-2, gather_index)
    return (
        torch.cat((prefix_k, key_states[..., -window_size:, :]), dim=-2),
        torch.cat((prefix_v, value_states[..., -window_size:, :]), dim=-2),
    )
