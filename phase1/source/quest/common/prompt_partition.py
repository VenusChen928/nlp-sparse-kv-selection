"""Prompt partition policies shared by formal Quest mechanism adapters."""

from __future__ import annotations

from typing import Any

import torch


MAX_QUESTION_SUFFIX_TOKENS = 128

# Search the final rendered prompt and use the final match. This is the only
# task-specific component; the prompt text and its whole-prompt tokenization
# remain unchanged.
RULER_QUESTION_MARKERS: dict[str, tuple[str, ...]] = {
    "niah_single_1": ("\nWhat is the special magic number for",),
    "niah_single_2": ("\nWhat is the special magic number for",),
    "niah_single_3": ("\nWhat is the special magic uuid for",),
    "niah_multikey_1": ("\nWhat is the special magic number for",),
    "niah_multikey_2": ("\nWhat is the special magic number for",),
    "niah_multikey_3": ("\nWhat is the special magic uuid for",),
    "niah_multivalue": ("\nWhat are all the special magic numbers for",),
    "niah_multiquery": ("\nWhat are all the special magic numbers for",),
    "vt": ("\nQuestion:",),
    "cwe": ("\nQuestion:",),
    "fwe": ("\nQuestion:",),
    "qa_1": ("\nQuestion:",),
    "qa_2": ("\nQuestion:",),
}


def find_ruler_question_marker(prompt_text: str, dataset: str) -> tuple[int, str]:
    if dataset not in RULER_QUESTION_MARKERS:
        raise ValueError(f"No RULER question marker configured for {dataset!r}")
    matches = [(prompt_text.rfind(marker), marker)
               for marker in RULER_QUESTION_MARKERS[dataset]]
    position, marker = max(matches, key=lambda item: item[0])
    if position < 0:
        raise ValueError(f"Question marker not found for {dataset!r}")
    return position, marker


def prepare_marker_partition(
    *, tokenizer: Any, prompt_text: str, dataset: str,
) -> tuple[dict[str, torch.Tensor], int, dict[str, Any]]:
    """Tokenize once and map the semantic marker to the original token stream."""
    marker_position, marker = find_ruler_question_marker(prompt_text, dataset)
    encoded_with_offsets = tokenizer(
        prompt_text,
        return_tensors="pt",
        add_special_tokens=False,
        return_offsets_mapping=True,
    )
    offsets = encoded_with_offsets.pop("offset_mapping")[0].tolist()
    question_token_start = next(
        (index for index, (_start, end) in enumerate(offsets) if end > marker_position),
        len(offsets),
    )
    suffix_tokens = len(offsets) - question_token_start
    if question_token_start <= 0 or suffix_tokens <= 0:
        raise ValueError(
            f"Invalid marker token boundary: start={question_token_start}, total={len(offsets)}"
        )
    if suffix_tokens > MAX_QUESTION_SUFFIX_TOKENS:
        raise ValueError(
            f"Question suffix has {suffix_tokens} tokens; maximum is "
            f"{MAX_QUESTION_SUFFIX_TOKENS}"
        )
    encoded = {
        "input_ids": encoded_with_offsets["input_ids"],
        "attention_mask": encoded_with_offsets.get(
            "attention_mask", torch.ones_like(encoded_with_offsets["input_ids"])
        ),
    }
    return encoded, question_token_start, {
        "question_sparse_boundary_policy": "from_question_marker_max128",
        "prompt_tokenization_policy": "whole_prompt_once_with_offsets",
        "question_sparse_marker": marker,
        "question_sparse_marker_character_position": marker_position,
        "question_sparse_start_position": question_token_start,
        "question_sparse_window_tokens_maximum": MAX_QUESTION_SUFFIX_TOKENS,
        "question_sparse_window_tokens_actual": suffix_tokens,
        "question_suffix_includes_chat_generation_scaffold": True,
        "question_suffix_includes_answer_prefix": True,
    }
