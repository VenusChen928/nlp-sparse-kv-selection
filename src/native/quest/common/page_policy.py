from __future__ import annotations

from dataclasses import dataclass
import math

import torch

from quest.common.metadata import build_page_extrema


@dataclass(frozen=True)
class QuestPagePlan:
    input_tokens: int
    token_budget: int
    page_size: int
    page_budget: int
    selected_token_capacity: int
    budget_mode: str
    token_budget_requested: int | None
    retention_ratio_requested: float | None

    @property
    def retention_ratio_actual(self) -> float:
        return min(self.selected_token_capacity, self.input_tokens) / self.input_tokens


def resolve_page_plan(
    input_tokens: int,
    page_size: int,
    token_budget: int | None = None,
    retention_ratio: float | None = None,
) -> QuestPagePlan:
    if input_tokens <= 0 or page_size <= 0:
        raise ValueError("input_tokens and page_size must be positive")
    if (token_budget is None) == (retention_ratio is None):
        raise ValueError("set exactly one of token_budget or retention_ratio")
    if retention_ratio is not None:
        if not 0 < retention_ratio <= 1:
            raise ValueError("retention_ratio must be in (0, 1]")
        resolved = max(1, math.floor(input_tokens * retention_ratio))
        mode = "relative_retention"
    else:
        assert token_budget is not None
        if token_budget <= 0:
            raise ValueError("token_budget must be positive")
        resolved = min(token_budget, input_tokens)
        mode = "fixed_token_budget"
    # Quest selects whole pages. The official evaluation patch floors K to pages;
    # its minimum-page guard is represented explicitly by the caller.
    page_budget = max(1, resolved // page_size)
    selected_capacity = min(input_tokens, page_budget * page_size)
    return QuestPagePlan(
        input_tokens=input_tokens,
        token_budget=resolved,
        page_size=page_size,
        page_budget=page_budget,
        selected_token_capacity=selected_capacity,
        budget_mode=mode,
        token_budget_requested=token_budget,
        retention_ratio_requested=retention_ratio,
    )


def quest_page_scores(query: torch.Tensor, keys: torch.Tensor, page_size: int) -> torch.Tensor:
    """Official Quest upper-bound score, for [B,H,1,D] Q and [B,H,K,D] K."""
    if query.shape[-2] != 1 or query.ndim != 4 or keys.ndim != 4:
        raise ValueError("Quest decode scoring expects Q=[B,H,1,D], K=[B,H,K,D]")
    if query.shape[:2] != keys.shape[:2] or query.shape[-1] != keys.shape[-1]:
        raise ValueError("query/key batch, head, and head_dim must match")
    page_min, page_max = build_page_extrema(keys, page_size)
    query_by_page = query.unsqueeze(-2)
    bounds = torch.where(query_by_page >= 0, page_max.unsqueeze(-3), page_min.unsqueeze(-3))
    return (query_by_page * bounds).sum(dim=-1).squeeze(-2).float()


def quest_page_mask(
    query: torch.Tensor,
    keys: torch.Tensor,
    page_size: int,
    page_budget: int,
    *,
    min_pages: int = 3,
    always_keep_last_page: bool = True,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return token mask [B,H,1,K] and selected page indices [B,H,P]."""
    num_pages = math.ceil(keys.shape[-2] / page_size)
    selected_pages = min(num_pages, max(min_pages, page_budget))
    scores = quest_page_scores(query, keys, page_size)
    if always_keep_last_page and selected_pages < num_pages:
        prior = scores[..., :-1].topk(selected_pages - 1, dim=-1).indices
        last = torch.full((*prior.shape[:-1], 1), num_pages - 1, dtype=prior.dtype, device=prior.device)
        selected = torch.cat((prior, last), dim=-1)
    else:
        selected = scores.topk(selected_pages, dim=-1).indices
    page_mask = torch.zeros_like(scores, dtype=torch.bool)
    page_mask.scatter_(-1, selected, True)
    token_pages = torch.arange(keys.shape[-2], device=keys.device) // page_size
    token_mask = page_mask.index_select(-1, token_pages).unsqueeze(-2)
    return token_mask, selected
