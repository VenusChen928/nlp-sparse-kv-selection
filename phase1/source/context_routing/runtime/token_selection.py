"""Exact token-selection contract shared by context-routing mechanisms."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Sequence, Tuple


TOKEN_SELECTION_CONTRACT = "exact_prompt_token_selection_v1"


def _sha256_json(values: Sequence[int]) -> str:
    payload = json.dumps(list(values), separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class TokenSelection:
    """One immutable selection over an already-tokenized full prompt."""

    input_ids: Tuple[int, ...]
    visible_prompt: Tuple[bool, ...]
    selected_indices: Tuple[int, ...]

    def __post_init__(self) -> None:
        if not self.input_ids:
            raise ValueError("token selection requires a non-empty full prompt")
        if len(self.input_ids) != len(self.visible_prompt):
            raise ValueError("input_ids and visible_prompt must have equal length")
        expected = tuple(index for index, visible in enumerate(self.visible_prompt) if visible)
        if self.selected_indices != expected:
            raise ValueError("selected_indices must exactly match visible_prompt")
        if not self.selected_indices:
            raise ValueError("token selection cannot be empty")
        if len(self.selected_indices) == len(self.input_ids):
            raise ValueError("token selection must hide at least one full-prompt token")
        if self.selected_indices[-1] != len(self.input_ids) - 1:
            raise ValueError("the final prompt token must remain selected")

    @property
    def selected_input_ids(self) -> Tuple[int, ...]:
        return tuple(self.input_ids[index] for index in self.selected_indices)

    @property
    def visibility_sha256(self) -> str:
        return hashlib.sha256(bytes(self.visible_prompt)).hexdigest()

    @property
    def selected_indices_sha256(self) -> str:
        return _sha256_json(self.selected_indices)

    @property
    def selected_input_ids_sha256(self) -> str:
        return _sha256_json(self.selected_input_ids)

    def provenance(self) -> dict[str, Any]:
        return {
            "token_selection_contract": TOKEN_SELECTION_CONTRACT,
            "visible_prompt_tokens": len(self.selected_indices),
            "masked_prompt_tokens": len(self.input_ids) - len(self.selected_indices),
            "visibility_sha256": self.visibility_sha256,
            "selected_indices_sha256": self.selected_indices_sha256,
            "selected_input_ids_sha256": self.selected_input_ids_sha256,
        }


def _flat_tokenizer_field(value: Any, field: str) -> list[Any]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if value and isinstance(value[0], list):
        if len(value) != 1:
            raise ValueError(f"tokenizer returned batched {field}; expected one prompt")
        value = value[0]
    return list(value)


def build_token_selection(
    tokenizer: Any,
    prompt_text: str,
    *,
    input_text: str,
    visible_input_spans: Sequence[Tuple[int, int]],
) -> TokenSelection:
    """Map visible character spans in one embedded input to exact prompt tokens."""
    input_start = prompt_text.find(input_text)
    if input_start < 0:
        raise ValueError("rendered prompt does not contain the exact input text")
    if prompt_text.find(input_text, input_start + 1) >= 0:
        raise ValueError("input text occurs more than once in rendered prompt")
    input_end = input_start + len(input_text)

    encoded = tokenizer(
        prompt_text,
        add_special_tokens=False,
        return_offsets_mapping=True,
    )
    input_ids = tuple(
        int(value) for value in _flat_tokenizer_field(encoded["input_ids"], "input_ids")
    )
    offsets = _flat_tokenizer_field(encoded["offset_mapping"], "offset_mapping")
    if len(input_ids) != len(offsets):
        raise ValueError("tokenizer input_ids and offset_mapping lengths differ")

    visible_prompt_spans = tuple(
        (input_start + int(start), input_start + int(end))
        for start, end in visible_input_spans
        if end > start
    )
    visibility = []
    for raw_start, raw_end in offsets:
        start, end = int(raw_start), int(raw_end)
        if end <= start:
            visibility.append(True)
            continue
        outside_input = start < input_start or end > input_end
        overlaps_visible = any(
            start < span_end and end > span_start
            for span_start, span_end in visible_prompt_spans
        )
        visibility.append(outside_input or overlaps_visible)

    visible_prompt = tuple(visibility)
    selected_indices = tuple(
        index for index, visible in enumerate(visible_prompt) if visible
    )
    return TokenSelection(
        input_ids=input_ids,
        visible_prompt=visible_prompt,
        selected_indices=selected_indices,
    )
