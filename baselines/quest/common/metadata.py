from __future__ import annotations

from dataclasses import dataclass
import math

import torch


def build_page_extrema(keys: torch.Tensor, page_size: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Build [B, KVH, pages, D] min/max without padding contamination."""
    if keys.ndim != 4 or keys.shape[-2] <= 0 or page_size <= 0:
        raise ValueError("keys must be [B,KVH,N,D] with positive N and page_size")
    length = keys.shape[-2]
    pad = (-length) % page_size
    if pad:
        shape = (*keys.shape[:-2], pad, keys.shape[-1])
        max_keys = torch.cat((keys, torch.full(shape, -torch.inf, dtype=keys.dtype, device=keys.device)), -2)
        min_keys = torch.cat((keys, torch.full(shape, torch.inf, dtype=keys.dtype, device=keys.device)), -2)
    else:
        min_keys = max_keys = keys
    page_shape = (*keys.shape[:2], math.ceil(length / page_size), page_size, keys.shape[-1])
    return min_keys.reshape(page_shape).amin(-2), max_keys.reshape(page_shape).amax(-2)


def build_page_means(keys: torch.Tensor, page_size: int) -> torch.Tensor:
    """Build [B, KVH, pages, D] means without counting padded positions."""
    if keys.ndim != 4 or keys.shape[-2] <= 0 or page_size <= 0:
        raise ValueError("keys must be [B,KVH,N,D] with positive N and page_size")
    length = keys.shape[-2]
    pad = (-length) % page_size
    if pad:
        shape = (*keys.shape[:-2], pad, keys.shape[-1])
        padded = torch.cat((keys, torch.zeros(shape, dtype=keys.dtype, device=keys.device)), -2)
    else:
        padded = keys
    pages = padded.reshape(*keys.shape[:2], math.ceil(length / page_size), page_size, keys.shape[-1])
    means = pages.mean(-2)
    final_count = length % page_size
    if final_count:
        means[..., -1, :] = pages[..., -1, :final_count, :].mean(-2)
    return means


@dataclass
class QuestMetadata:
    page_min: torch.Tensor
    page_max: torch.Tensor
    sequence_length: int
    page_size: int
    page_mean: torch.Tensor | None = None

    @classmethod
    def from_keys(
        cls, keys: torch.Tensor, page_size: int, *, maintain_mean: bool = False
    ) -> "QuestMetadata":
        page_min, page_max = build_page_extrema(keys, page_size)
        page_mean = build_page_means(keys, page_size) if maintain_mean else None
        return cls(page_min, page_max, int(keys.shape[-2]), page_size, page_mean)

    def append(self, new_keys: torch.Tensor) -> None:
        if new_keys.ndim != 4 or new_keys.shape[-2] != 1:
            raise ValueError("incremental metadata update expects one Key token")
        current_page_count = self.sequence_length % self.page_size
        if current_page_count == 0:
            self.page_min = torch.cat((self.page_min, new_keys), dim=-2)
            self.page_max = torch.cat((self.page_max, new_keys), dim=-2)
            if self.page_mean is not None:
                self.page_mean = torch.cat((self.page_mean, new_keys), dim=-2)
        else:
            self.page_min[..., -1:, :] = torch.minimum(self.page_min[..., -1:, :], new_keys)
            self.page_max[..., -1:, :] = torch.maximum(self.page_max[..., -1:, :], new_keys)
            if self.page_mean is not None:
                old_mean = self.page_mean[..., -1:, :]
                self.page_mean[..., -1:, :] = (
                    old_mean * current_page_count + new_keys
                ) / (current_page_count + 1)
        self.sequence_length += 1


def grouped_quest_page_scores(
    query: torch.Tensor,
    metadata: QuestMetadata,
) -> torch.Tensor:
    """Return [B,QH,pages] scores while preserving GQA KV-head grouping."""
    if query.ndim != 4 or query.shape[-2] != 1:
        raise ValueError("query must be [B,QH,1,D]")
    batch, query_heads, _, dim = query.shape
    kv_heads = metadata.page_min.shape[1]
    if query_heads % kv_heads or metadata.page_min.shape[-1] != dim:
        raise ValueError("query heads must be divisible by metadata KV heads")
    groups = query_heads // kv_heads
    grouped_query = query.reshape(batch, kv_heads, groups, 1, dim)
    bound = torch.where(
        grouped_query >= 0,
        metadata.page_max.unsqueeze(2),
        metadata.page_min.unsqueeze(2),
    )
    return (grouped_query * bound).sum(-1, dtype=torch.float32).reshape(batch, query_heads, -1)


def grouped_mean_page_scores(query: torch.Tensor, metadata: QuestMetadata) -> torch.Tensor:
    """Return q dot mean(K_page) scores as [B,QH,pages] for GQA models."""
    if query.ndim != 4 or query.shape[-2] != 1:
        raise ValueError("query must be [B,QH,1,D]")
    if metadata.page_mean is None:
        raise RuntimeError("mean page metadata was not initialized")
    batch, query_heads, _, dim = query.shape
    kv_heads = metadata.page_mean.shape[1]
    if query_heads % kv_heads or metadata.page_mean.shape[-1] != dim:
        raise ValueError("query heads must be divisible by metadata KV heads")
    groups = query_heads // kv_heads
    grouped_query = query.reshape(batch, kv_heads, groups, 1, dim)
    scores = (grouped_query * metadata.page_mean.unsqueeze(2)).sum(-1, dtype=torch.float32)
    return scores.reshape(batch, query_heads, -1)


def select_quest_pages(
    scores: torch.Tensor,
    page_budget: int,
    *,
    min_pages: int,
    always_keep_last_page: bool,
) -> torch.Tensor:
    num_pages = scores.shape[-1]
    selected_pages = min(num_pages, max(min_pages, page_budget))
    if always_keep_last_page and selected_pages < num_pages:
        prior = scores[..., :-1].topk(selected_pages - 1, dim=-1).indices
        last = torch.full((*prior.shape[:-1], 1), num_pages - 1, dtype=prior.dtype, device=prior.device)
        return torch.cat((prior, last), -1)
    return scores.topk(selected_pages, dim=-1).indices


def selected_token_indices(
    selected_pages: torch.Tensor,
    page_size: int,
    sequence_length: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    offsets = torch.arange(page_size, device=selected_pages.device)
    indices = (selected_pages.unsqueeze(-1) * page_size + offsets).flatten(-2)
    valid = indices < sequence_length
    return indices.clamp_max(sequence_length - 1), valid


def gather_gqa_kv(
    states: torch.Tensor,
    token_indices: torch.Tensor,
) -> torch.Tensor:
    """Gather [B,QH,T,D] from [B,KVH,N,D] using per-query-head indices."""
    batch, kv_heads, length, dim = states.shape
    query_heads = token_indices.shape[1]
    if query_heads % kv_heads:
        raise ValueError("query heads must be divisible by KV heads")
    groups = query_heads // kv_heads
    grouped_indices = token_indices.reshape(batch, kv_heads, groups, -1)
    grouped_states = states.unsqueeze(2).expand(-1, -1, groups, -1, -1)
    gathered = torch.gather(
        grouped_states, 3, grouped_indices.unsqueeze(-1).expand(-1, -1, -1, -1, dim)
    )
    return gathered.reshape(batch, query_heads, -1, dim)


def exact_rerank_pages(
    query: torch.Tensor,
    keys: torch.Tensor,
    candidate_pages: torch.Tensor,
    page_size: int,
    final_page_budget: int,
    *,
    min_pages: int,
    always_keep_last_page: bool,
) -> torch.Tensor:
    """Rerank extrema-recalled pages by their true maximum token q·k."""
    if query.ndim != 4 or query.shape[-2] != 1:
        raise ValueError("query must be [B,QH,1,D]")
    if candidate_pages.ndim != 3 or candidate_pages.shape[:2] != query.shape[:2]:
        raise ValueError("candidate_pages must be [B,QH,C]")
    indices, valid = selected_token_indices(candidate_pages, page_size, keys.shape[-2])
    candidate_keys = gather_gqa_kv(keys, indices)
    token_scores = torch.matmul(query, candidate_keys.transpose(-2, -1)).float()
    token_scores.masked_fill_(~valid.unsqueeze(-2), -torch.inf)
    candidate_count = candidate_pages.shape[-1]
    exact_scores = token_scores.reshape(
        *candidate_pages.shape[:2], candidate_count, page_size
    ).amax(-1)
    selected_count = min(candidate_count, max(min_pages, final_page_budget))
    if selected_count == candidate_count:
        return candidate_pages
    if always_keep_last_page:
        last_page = math.ceil(keys.shape[-2] / page_size) - 1
        last_mask = candidate_pages == last_page
        if not bool(last_mask.any(dim=-1).all()):
            raise RuntimeError("last page is missing from exact-rerank candidates")
        prior_scores = exact_scores.masked_fill(last_mask, -torch.inf)
        prior_slots = prior_scores.topk(selected_count - 1, dim=-1).indices
        prior_pages = torch.gather(candidate_pages, -1, prior_slots)
        last = torch.full(
            (*prior_pages.shape[:-1], 1), last_page,
            dtype=prior_pages.dtype, device=prior_pages.device,
        )
        return torch.cat((prior_pages, last), -1)
    slots = exact_scores.topk(selected_count, dim=-1).indices
    return torch.gather(candidate_pages, -1, slots)
