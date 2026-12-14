"""Interface between the shared experiment harness and one oracle mechanism."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Protocol

import torch

from context_routing.common.token_selection import TokenSelection

from .evidence import EvidenceBundle


@dataclass(frozen=True)
class MechanismResult:
    pred: str
    metrics: Dict[str, Any]
    provenance: Dict[str, Any]


class OracleMechanism(Protocol):
    """A cache/prompt mechanism; task evidence remains a shared input."""

    name: str
    contract_version: str

    @property
    def protocol_metadata(self) -> Dict[str, Any]: ...

    def setup(self, model: torch.nn.Module) -> None: ...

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
    ) -> MechanismResult: ...

    def reset_after_error(self) -> None: ...
