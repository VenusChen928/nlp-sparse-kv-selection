"""Evidence coordinates and scoring-only suffixes on the canonical token stream."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import hashlib
import re

import numpy as np
from RULER.pred_pipeline.inference import build_ruler_prompt
from quest.common.prompt_partition import find_ruler_question_marker
from context_routing.oracle_ceiling.common.evidence import build_evidence_bundle, locate_input_in_prompt


NEEDLE = re.compile(r"One of the special magic (?:numbers|uuids) for (\S+) is: ([\w-]+)\.")
QUESTION_KEY = re.compile(r" for (\S+) mentioned in the provided text")
MODE = "chat_with_answer_prefix"


def ids_hash(ids):
    return hashlib.sha256(np.asarray(ids, dtype="<i4").tobytes()).hexdigest()


@dataclass
class Item:
    row: dict
    ids: list
    cut: int
    marker_token: int
    spans: list
    branches: dict
    audit: dict


def prepare_item(row, tokenizer, qa_root, need_suffix, *, measure_prefix=False):
    task = row["task"]
    prompt, _ = build_ruler_prompt(tokenizer, row, MODE)
    encoded = tokenizer(prompt, add_special_tokens=False, return_offsets_mapping=True)
    ids = encoded.input_ids
    offsets = encoded.offset_mapping
    starts, ends = zip(*offsets)
    offset, _ = locate_input_in_prompt(prompt, row["input"])
    marker, _ = find_ruler_question_marker(prompt, task)
    boundary = bisect_right(ends, marker)
    cut = min(boundary, len(ids) - 32)
    spans, warnings, donors = [], [], []
    def add(start, end, role, name, group):
        left, right = bisect_right(ends, start), bisect_left(starts, end)
        decoded = tokenizer.decode(ids[left:right], clean_up_tokenization_spaces=False)
        expected = prompt[start:end]
        # A boundary token can also encode adjacent punctuation or whitespace.
        if not left < right <= boundary or expected not in decoded:
            warnings.append(f"{role}: token span {left}..{right} differs from annotated text")
        spans.append(dict(role=role, name=name, group=group, start=left, end=right,
                          expected=expected, decoded=decoded))

    if task.startswith("niah_"):
        key = QUESTION_KEY.search(prompt[marker:]).group(1)
        values = []
        for match in NEEDLE.finditer(prompt, offset, marker):
            k, v = match.groups()
            target = k == key
            add(*match.span(1), "target_key" if target else "distractor_key", k, k)
            add(*match.span(2), "target" if target else "distractor_value", v, k)
            if target:
                values.append(v)
            elif v not in row["outputs"]:
                donors.append(k)
        if sorted(values) != sorted(row["outputs"]) or len(values) != (4 if task == "niah_multivalue" else 1):
            warnings.append("parsed target values disagree with reference or required cardinality")
    else:
        bundle = build_evidence_bundle(task, row, qa_root)
        if not bundle.structurally_valid:
            warnings.append(str(bundle.audit))
        if task == "qa_1":
            for start, end in bundle.evidence_spans:
                add(offset+start, offset+end, "target", "gold document", "gold document")
            from context_routing.oracle_ceiling.common.evidence import _document_blocks
            for doc in _document_blocks(row["input"])[0]:
                if doc["block_span"] not in bundle.evidence_spans:
                    add(offset+doc["block_span"][0], offset+doc["block_span"][1],
                        "distractor_doc", str(doc["number"]), str(doc["number"]))
        else:
            from context_routing.oracle_ceiling.common.evidence import _CWE_ENTRY
            targets = {w.casefold() for w in row["outputs"]}
            for match in _CWE_ENTRY.finditer(row["input"]):
                word = match.group(2)
                add(offset+match.start(2), offset+match.end(2),
                    "target" if word.casefold() in targets else "distractor_word", word, word)
    branches = {"correct": ids[cut:]}
    suffixes = {}
    donor_key = None
    def save(name, branch_ids):
        if len(branch_ids) != len(ids) or branch_ids[:boundary] != ids[:boundary]:
            return False
        branches[name] = branch_ids[cut:]
        suffixes[name] = tokenizer.decode(branch_ids[boundary:], clean_up_tokenization_spaces=False)
        return True
    save("correct", ids)
    if need_suffix and task == "niah_multikey_2":
        suffix = prompt[marker:]
        if suffix.count(key) != 2 or key not in row["answer_prefix"]:
            raise ValueError("NIAH key must occur in both private suffix locations")
        # Tokenize the boundary token and suffix locally. Verify the chosen
        # replacement again on the complete rendered prompt.
        prefix_end = max(0, boundary - 4)
        local_start = starts[prefix_end]
        for name, candidates in (("blind", ("neutral" + "-x"*n for n in range(1,33))),
                                 ("mismatched", dict.fromkeys(donors))):
            for donor in candidates:
                if donor == key or (name == "blind" and donor in prompt[:marker]):
                    continue
                new_suffix = suffix.replace(key, donor)
                local = tokenizer.encode(prompt[local_start:marker]+new_suffix, add_special_tokens=False)
                if len(local) != len(ids)-prefix_end:
                    continue
                branch = tokenizer.encode(prompt[:marker]+new_suffix, add_special_tokens=False)
                if save(name, branch):
                    if name == "mismatched":
                        donor_key = donor
                    break
            else:
                warnings.append(f"no eligible {name} suffix")
    elif need_suffix and task in ("cwe", "qa_1"):
        # Mask the content tokens of the question and the informative CWE
        # answer prefix with one neutral token per original token.
        neutral = tokenizer.encode(" x", add_special_tokens=False)
        assert len(neutral) == 1
        branch = ids.copy()
        regions = [(marker+len("\nQuestion:"), offset+len(row["input"]))]
        if task == "cwe":
            regions.append((len(prompt)-len(row["answer_prefix"]), len(prompt)))
        for start, end in regions:
            for j in range(bisect_right(ends, start), bisect_left(starts, end)):
                branch[j] = neutral[0]
        if branch == ids or not save("blind", branch):
            raise ValueError("invalid blind scoring suffix")
    audit = dict(task=task, index=row["index"], actual_prompt_tokens=len(ids),
                 input_sha256=hashlib.sha256(row["input"].encode()).hexdigest(),
                 generation_prompt_sha256=ids_hash(ids), scoring_branch_start=cut, protected_start=len(ids)-32,
                 protected_stop=len(ids), suffixes=suffixes,
                 suffix_lengths={k:len(v) for k,v in branches.items()},
                 donor_key=donor_key,
                 donor_values=sorted({s["expected"] for s in spans if s["role"]=="distractor_value" and s["group"]==donor_key}),
                 flags=warnings)
    if measure_prefix:
        context_start = bundle.context_span[0] if task == "qa_1" else row["input"].index("\n") + 1
        audit["prefix_end"] = bisect_left(starts, offset + context_start)
    return Item(row, ids, cut, boundary, spans, branches, audit)
