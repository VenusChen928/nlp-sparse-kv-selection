"""Prompt/cache protocol for the gold-answer-only oracle."""

from __future__ import annotations

import hashlib
from typing import Any, Dict

import torch

from RULER.pred_pipeline.inference import build_ruler_prompt
from context_routing.common.token_selection import TokenSelection

from context_routing.oracle_ceiling.common.evidence import EvidenceBundle
from context_routing.oracle_ceiling.common.protocol import MechanismResult

from .generation import generate_gold_answer_only


class GoldAnswerOnly:
    name = "gold_answer_only"
    contract_version = "gold_answer_only_v1"

    @property
    def protocol_metadata(self) -> Dict[str, Any]:
        return {
            "full_context_prefilled": False,
            "selection_materialization": "structured_text_rebuild_and_retokenize",
            "first_token_policy": "native_logits_from_gold_only_prompt_prefill",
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
        reduced_row = dict(row)
        reduced_row["input"] = bundle.reduced_input
        prompt, prompt_meta = build_ruler_prompt(tokenizer, reduced_row, prompt_mode)
        pred, metrics = generate_gold_answer_only(
            model, tokenizer, prompt, max_new_tokens
        )
        provenance = {
            "reduced_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "gold_context_chars": sum(end - start for start, end in bundle.evidence_spans),
            **prompt_meta,
        }
        return MechanismResult(pred=pred, metrics=metrics, provenance=provenance)

    def reset_after_error(self) -> None:
        return None
