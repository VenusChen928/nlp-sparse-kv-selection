"""Shared gold-evidence extraction and label diagnostics for active oracles.

This module deliberately has no dependency on either mechanism package.
The oracle workspace owns both its evidence contract and audit provenance.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

from context_routing.common.token_selection import TokenSelection, build_token_selection


SUPPORTED_TASKS = ("cwe", "qa_1", "qa_2")
TASK_EVIDENCE_POLICIES = {
    "cwe": "cwe_gold_word_occurrences",
    "qa_1": "qa_gold_documents",
    "qa_2": "qa_gold_documents",
}
QA_SOURCE_FILES = {
    "qa_1": "squad_gold.json",
    "qa_2": "hotpotqa_gold.json",
}

_DOC_HEADER = re.compile(r"(?:^|\n\n)Document\s+(\d+):\n")
_CWE_ENTRY = re.compile(r"(\d+)\.\s(.*?)(?=\s\d+\.\s|\nQuestion:)", re.DOTALL)


@dataclass(frozen=True)
class EvidenceBundle:
    """One row's reduced prompt input, full-input visibility, and audit record."""

    task: str
    evidence_policy: str
    full_input: str
    reduced_input: str
    evidence_spans: Tuple[Tuple[int, int], ...]
    always_visible_spans: Tuple[Tuple[int, int], ...]
    context_span: Tuple[int, int]
    audit: Dict[str, Any]

    @property
    def visible_input_spans(self) -> Tuple[Tuple[int, int], ...]:
        return merge_spans((*self.always_visible_spans, *self.evidence_spans))

    @property
    def structurally_valid(self) -> bool:
        return bool(self.audit.get("structurally_valid"))


def _normalized(value: str) -> str:
    return " ".join(value.split()).casefold()


def _dedupe(values: Iterable[Any]) -> List[str]:
    result: List[str] = []
    seen = set()
    for value in values:
        item = str(value).strip()
        key = item.casefold()
        if item and key not in seen:
            seen.add(key)
            result.append(item)
    return result


def merge_spans(spans: Sequence[Tuple[int, int]]) -> Tuple[Tuple[int, int], ...]:
    ordered = sorted((int(start), int(end)) for start, end in spans if end > start)
    merged: List[List[int]] = []
    for start, end in ordered:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return tuple((start, end) for start, end in merged)


@lru_cache(maxsize=4)
def _load_qa_source(path_string: str) -> Dict[str, List[str]]:
    path = Path(path_string)
    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"QA gold source is not a mapping: {path}")
    return {str(question): [str(doc) for doc in docs] for question, docs in raw.items()}


def _question_from_input(input_text: str) -> str:
    marker = "\nQuestion:"
    offset = input_text.rfind(marker)
    if offset < 0:
        raise ValueError("input has no final Question: marker")
    return input_text[offset + len(marker) :].strip()


def _lookup_gold_docs(task: str, question: str, qa_source_root: Path) -> Tuple[List[str], str]:
    source_path = qa_source_root / QA_SOURCE_FILES[task]
    source = _load_qa_source(str(source_path.resolve()))
    if question in source:
        return source[question], "exact"
    normalized_question = _normalized(question)
    matches = [docs for key, docs in source.items() if _normalized(key) == normalized_question]
    if len(matches) == 1:
        return matches[0], "normalized"
    return [], "missing" if not matches else "ambiguous"


def _document_blocks(input_text: str) -> Tuple[List[Dict[str, Any]], int, int]:
    headers = list(_DOC_HEADER.finditer(input_text))
    if not headers:
        raise ValueError("QA input has no Document N blocks")
    question_tail = input_text.rfind("\n\nAnswer the question based on the given documents.")
    if question_tail < 0:
        question_tail = input_text.rfind("\nQuestion:")
    if question_tail < 0:
        raise ValueError("QA input has no question tail")
    blocks: List[Dict[str, Any]] = []
    for index, header in enumerate(headers):
        block_start = header.start()
        block_end = headers[index + 1].start() if index + 1 < len(headers) else question_tail
        if block_end > question_tail:
            block_end = question_tail
        content_start = header.end()
        content = input_text[content_start:block_end].strip()
        blocks.append(
            {
                "number": int(header.group(1)),
                "block_span": (block_start, block_end),
                "content_span": (content_start, block_end),
                "content": content,
            }
        )
    return blocks, headers[0].start(), question_tail


def _build_qa_bundle(
    task: str,
    row: Dict[str, Any],
    qa_source_root: Path,
) -> EvidenceBundle:
    input_text = str(row["input"])
    answers = _dedupe(row.get("outputs", []))
    question = _question_from_input(input_text)
    gold_docs, lookup = _lookup_gold_docs(task, question, qa_source_root)
    blocks, context_start, context_end = _document_blocks(input_text)

    selected: List[Dict[str, Any]] = []
    match_methods: List[str] = []
    missing: List[int] = []
    ambiguous: List[int] = []
    used_numbers = set()
    for gold_index, gold_doc in enumerate(gold_docs):
        exact = [block for block in blocks if block["content"].strip() == gold_doc.strip()]
        candidates = exact
        method = "exact"
        if not candidates:
            gold_normalized = _normalized(gold_doc)
            candidates = [
                block for block in blocks if _normalized(str(block["content"])) == gold_normalized
            ]
            method = "normalized"
        candidates = [block for block in candidates if block["number"] not in used_numbers]
        if len(candidates) == 1:
            selected.append(candidates[0])
            used_numbers.add(candidates[0]["number"])
            match_methods.append(method)
        elif not candidates:
            missing.append(gold_index)
        else:
            ambiguous.append(gold_index)

    selected.sort(key=lambda block: block["block_span"][0])
    evidence_spans = tuple(block["block_span"] for block in selected)
    reduced_input = input_text[:context_start]
    reduced_input += "".join(input_text[start:end] for start, end in evidence_spans)
    reduced_input += input_text[context_end:]

    gold_text = "\n".join(str(block["content"]) for block in selected).casefold()
    answer_hits = [answer for answer in answers if answer.casefold() in gold_text]
    nonextractive_labels = bool(answers) and all(
        answer.casefold() in {"yes", "no"} for answer in answers
    )
    expected = len(gold_docs)
    structurally_valid = (
        lookup in {"exact", "normalized"}
        and expected > 0
        and len(selected) == expected
        and not missing
        and not ambiguous
    )
    audit: Dict[str, Any] = {
        "task": task,
        "evidence_policy": TASK_EVIDENCE_POLICIES[task],
        "label_validation_policy": "qa_source_docs_uniquely_matched_to_frozen_input",
        "question": question,
        "answers": answers,
        "gold_source_lookup": lookup,
        "expected_gold_docs": expected,
        "matched_gold_docs": len(selected),
        "matched_document_numbers": [block["number"] for block in selected],
        "match_methods": match_methods,
        "missing_gold_doc_indices": missing,
        "ambiguous_gold_doc_indices": ambiguous,
        "answer_string_hits": answer_hits,
        "answer_string_covered": bool(answer_hits),
        "answer_string_coverage_applicable": not nonextractive_labels,
        "structurally_valid": structurally_valid,
        "semantic_label_status": "manual_review_required",
        "warnings": [],
    }
    if not audit["answer_string_covered"] and not nonextractive_labels:
        audit["warnings"].append("answer_string_not_found_in_gold_docs")
    if lookup not in {"exact", "normalized"}:
        audit["warnings"].append("question_missing_or_ambiguous_in_gold_source")
    if not structurally_valid:
        audit["warnings"].append("gold_document_mapping_invalid")

    return EvidenceBundle(
        task=task,
        evidence_policy=TASK_EVIDENCE_POLICIES[task],
        full_input=input_text,
        reduced_input=reduced_input,
        evidence_spans=evidence_spans,
        always_visible_spans=((0, context_start), (context_end, len(input_text))),
        context_span=(context_start, context_end),
        audit=audit,
    )


def _build_cwe_bundle(task: str, row: Dict[str, Any]) -> EvidenceBundle:
    input_text = str(row["input"])
    answers = _dedupe(row.get("outputs", []))
    entries = list(_CWE_ENTRY.finditer(input_text))
    if not entries:
        raise ValueError("CWE input has no numbered entries")
    context_start = entries[0].start()
    question_start = input_text.rfind("\nQuestion:")
    if question_start < 0:
        raise ValueError("CWE input has no final Question: marker")
    context_end = question_start

    parsed = [(match, match.group(2).strip()) for match in entries]
    counts = Counter(word.casefold() for _, word in parsed)
    answer_keys = {answer.casefold() for answer in answers}
    selected = [(match, word) for match, word in parsed if word.casefold() in answer_keys]
    evidence_spans = tuple((match.start(), match.end()) for match, _ in selected)

    selected_text = " ".join(input_text[start:end].strip() for start, end in evidence_spans)
    reduced_input = input_text[:context_start].rstrip() + "\n" + selected_text
    reduced_input += input_text[context_end:]

    answer_counts = {answer: counts.get(answer.casefold(), 0) for answer in answers}
    nonanswer_counts = [count for word, count in counts.items() if word not in answer_keys]
    minimum_answer = min(answer_counts.values()) if answer_counts else 0
    maximum_nonanswer = max(nonanswer_counts, default=0)
    all_present = bool(answers) and all(count > 0 for count in answer_counts.values())
    top_k_consistent = all_present and minimum_answer >= maximum_nonanswer
    tie_at_cutoff = top_k_consistent and minimum_answer == maximum_nonanswer
    unique_answers = len(answers) == 10
    structurally_valid = unique_answers and top_k_consistent
    audit: Dict[str, Any] = {
        "task": task,
        "evidence_policy": TASK_EVIDENCE_POLICIES[task],
        "label_validation_policy": "full_word_list_recounted_against_labeled_top10",
        "question": _question_from_input(input_text),
        "answers": answers,
        "num_numbered_entries": len(entries),
        "num_selected_entries": len(selected),
        "answer_counts": answer_counts,
        "unique_answer_count": len(answers),
        "all_answers_present": all_present,
        "minimum_answer_count": minimum_answer,
        "maximum_nonanswer_count": maximum_nonanswer,
        "top_k_label_consistent": top_k_consistent,
        "tie_at_cutoff": tie_at_cutoff,
        "structurally_valid": structurally_valid,
        "semantic_label_status": "count_verified" if structurally_valid else "invalid",
        "warnings": [],
    }
    if not unique_answers:
        audit["warnings"].append("expected_10_unique_outputs")
    if not all_present:
        audit["warnings"].append("labeled_word_missing_from_context")
    if not top_k_consistent:
        audit["warnings"].append("labels_are_not_top_frequency_words")
    if tie_at_cutoff:
        audit["warnings"].append("tie_at_top10_cutoff")

    return EvidenceBundle(
        task=task,
        evidence_policy=TASK_EVIDENCE_POLICIES[task],
        full_input=input_text,
        reduced_input=reduced_input,
        evidence_spans=evidence_spans,
        always_visible_spans=((0, context_start), (context_end, len(input_text))),
        context_span=(context_start, context_end),
        audit=audit,
    )


def build_evidence_bundle(
    task: str,
    row: Dict[str, Any],
    qa_source_root: Path,
) -> EvidenceBundle:
    """Build the task-specific oracle evidence and its auditable provenance."""
    if task not in SUPPORTED_TASKS:
        raise ValueError(f"unsupported reliable-oracle task: {task}")
    if task in QA_SOURCE_FILES:
        return _build_qa_bundle(task, row, qa_source_root)
    return _build_cwe_bundle(task, row)


def locate_input_in_prompt(prompt_text: str, input_text: str) -> Tuple[int, int]:
    """Locate the exact stored RULER input inside the rendered model prompt."""
    start = prompt_text.find(input_text)
    if start < 0:
        raise ValueError("rendered prompt does not contain the exact RULER input")
    if prompt_text.find(input_text, start + 1) >= 0:
        raise ValueError("RULER input occurs more than once in rendered prompt")
    return start, start + len(input_text)


def token_visibility_mask(tokenizer: Any, prompt_text: str, bundle: EvidenceBundle) -> List[bool]:
    """Map gold/full-input character spans to a token-level in-place mask."""
    return list(build_gold_token_selection(tokenizer, prompt_text, bundle).visible_prompt)


def build_gold_token_selection(
    tokenizer: Any,
    prompt_text: str,
    bundle: EvidenceBundle,
) -> TokenSelection:
    """Build the exact full-prompt token selection shared by oracle mechanisms."""
    locate_input_in_prompt(prompt_text, bundle.full_input)
    return build_token_selection(
        tokenizer,
        prompt_text,
        input_text=bundle.full_input,
        visible_input_spans=bundle.visible_input_spans,
    )
