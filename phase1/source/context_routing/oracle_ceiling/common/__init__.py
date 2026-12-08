"""Shared contracts for active, evidence-grounded oracle mechanisms."""

from .evidence import (
    EvidenceBundle,
    TASK_EVIDENCE_POLICIES,
    build_evidence_bundle,
    build_gold_token_selection,
)
from .protocol import MechanismResult, OracleMechanism

__all__ = [
    "EvidenceBundle",
    "MechanismResult",
    "OracleMechanism",
    "TASK_EVIDENCE_POLICIES",
    "build_evidence_bundle",
    "build_gold_token_selection",
]
