"""Prompt/cache protocol for the matched gold-token reprefill oracle."""

from __future__ import annotations

from typing import Any, Dict

import torch

from context_routing.common.token_selection import TokenSelection
from context_routing.oracle_ceiling.common.evidence import EvidenceBundle
from context_routing.oracle_ceiling.common.protocol import MechanismResult

from .generation import generate_gold_token_reprefill


class GoldTokenReprefill:
    name = "gold_token_reprefill"
    contract_version = "gold_token_reprefill_v1"

    @property
    def protocol_metadata(self) -> Dict[str, Any]:
        return {
            "full_context_prefilled": True,
            "selection_materialization": "exact_full_prompt_token_gather",
            "full_prefill_cache_reused": False,
            "full_prefill_cache_discarded": True,
            "full_prefill_logits_used": False,
            "selected_tokens_reprefilled": True,
            "position_policy": "compact_contiguous_from_zero",
            "first_token_policy": "native_logits_from_selected_token_reprefill",
            "kv_budget": None,
        }

    def setup(self, model: torch.nn.Module) -> None:
        return None

    def generate(
        self,
        *,
        model: torch.nn.Module,
        tokenizer: Any,
        row: Dict[str, Any],
        bundle: EvidenceBundle,
        selection: TokenSelection,
        full_prompt: str,
        prompt_mode: str,
        max_new_tokens: int,
    ) -> MechanismResult:
        pred, metrics = generate_gold_token_reprefill(
            model,
            tokenizer,
            selection,
            max_new_tokens,
        )
        provenance = {
            "gold_context_chars": sum(end - start for start, end in bundle.evidence_spans),
            **selection.provenance(),
        }
        return MechanismResult(pred=pred, metrics=metrics, provenance=provenance)

    def reset_after_error(self) -> None:
        return None
