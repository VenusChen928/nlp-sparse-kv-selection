"""Prompt/cache protocol for the gold in-place-mask oracle."""

from __future__ import annotations

from typing import Any, Dict, Optional

import torch

from context_routing.common.token_selection import TokenSelection
from context_routing.oracle_ceiling.common.evidence import EvidenceBundle
from context_routing.oracle_ceiling.common.protocol import MechanismResult

from .generation import generate_gold_inplace_mask
from .inplace_mask import InplaceGoldMask, enable_inplace_gold_mask


class GoldInplaceMask:
    name = "gold_inplace_mask"
    contract_version = "gold_inplace_mask_v1"

    def __init__(self) -> None:
        self.controller: Optional[InplaceGoldMask] = None

    @property
    def protocol_metadata(self) -> Dict[str, Any]:
        return {
            "full_context_prefilled": True,
            "first_token_policy": "crop_and_replay_prefix_tail_under_gold_mask",
            "selection_materialization": "exact_full_prompt_token_visibility",
            "full_prefill_cache_reused": True,
            "kv_budget": None,
            "kv_eviction": False,
        }

    def setup(self, model: torch.nn.Module) -> None:
        self.controller = enable_inplace_gold_mask(model)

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
        if self.controller is None:
            raise RuntimeError("GoldInplaceMask.setup() was not called")
        pred, metrics = generate_gold_inplace_mask(
            model,
            tokenizer,
            self.controller,
            selection,
            max_new_tokens,
        )
        provenance = {
            "gold_context_chars": sum(end - start for start, end in bundle.evidence_spans),
            **selection.provenance(),
        }
        return MechanismResult(pred=pred, metrics=metrics, provenance=provenance)

    def reset_after_error(self) -> None:
        if self.controller is not None:
            self.controller.disable()
