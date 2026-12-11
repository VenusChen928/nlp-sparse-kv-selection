"""Run a registered low-score E5 correction and retain first-selection evidence."""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import torch

from campaign import GEOMETRY, HISTORICAL, ROOT, validate

sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native"), str(ROOT / "experiments/e0_replay")]
from kv_selection.posthoc_masks import summarize_prefix, whole_from_value
from kv_selection.prefix_masks import restore_prefix
from kv_selection.replay import Replay, exchange_positions
from preflight import register
from run import run


def digest_layers(values):
    digest = hashlib.sha256()
    for ids in values:
        digest.update(ids.astype("<i4", copy=False).tobytes())
    return digest.hexdigest()


def check_lowest_mask(raw, selected, gold, cut):
    """Independently check the net set change, including nested sentence restoration."""
    inside = np.isin(raw, gold)
    eligible = (raw < cut) & ~inside
    missing = len(gold) - inside.sum(axis=-1)
    remaining = np.cumsum(eligible[:, ::-1], axis=-1)[:, ::-1]
    expected = eligible & (remaining <= missing[:, None])
    actual = np.stack([~np.isin(head, result, assume_unique=True)
                       for head, result in zip(raw, selected, strict=True)])
    if not np.array_equal(actual, expected):
        raise ValueError("Evicted original IDs differ from the lowest eligible ranks")
    return actual


class CorrectedReplay(Replay):
    def __init__(self, model, item, arm, cfg, reference, *, geometry, historical, positions):
        super().__init__(model, item, arm, cfg, reference)
        self.pos = positions[item.audit["input_sha256"]]
        self.geometry = geometry.get(self.pos)
        self.history = historical.get(self.pos)
        self.whole = arm == "snap_gold_needle"
        self.partial = cfg.get("restoration_policy") == "eligible_document_prefix"
        self.evidence_arm = "snap_gold" if self.whole else arm
        self.out = Path(cfg["output"]) / "visibility"
        self.prefix = item.audit["prefix_end"]
        self.prefix_counts = {key: np.zeros(3, dtype=np.int64) for key in ("original", "corrected", "defective")}
        self.original, self.high_counts = [], []
        self.evictions = hashlib.sha256()
        self.hashes = {k: hashlib.sha256() for k in ("defective", "whole_or_document", "x4")}
        self.distractor = np.zeros(self.n, dtype=np.uint8)
        for s in item.spans:
            kinds = {"distractor_key": 1, "distractor_value": 2, "distractor_doc": 4}
            if s["role"] in kinds:
                self.distractor[s["start"]:s["end"]] |= kinds[s["role"]]
        if self.geometry:
            assert self.geometry["input_sha256"] == item.audit["input_sha256"]
            assert self.geometry["prompt_sha256"] == item.audit["generation_prompt_sha256"]
            assert (self.prefix, item.cut) == (self.geometry["prefix_end"], self.geometry["cut"])
        spans = (self.geometry["gold_spans"] if self.whole else
                 [(s["start"], s["end"]) for s in item.spans if s["role"] == "target"])
        self.gold = np.unique(np.concatenate([np.arange(a, b) for a, b in spans]))

    def transform_selection(self, choices, layer):
        assert layer == len(self.original)
        raw = choices.cpu().numpy()
        self.original.append(raw[0].astype("<i4"))
        args = (raw, self.item, self.evidence_arm, self.cfg["seed"] + layer, self.partial)
        final = exchange_positions(*args)[0]
        old = exchange_positions(*args, historical=True)[0]
        self.hashes["defective"].update(old.astype("<i4").tobytes())
        if self.whole:
            span, = self.geometry["gold_spans"]
            final = whole_from_value(final, *span, self.item.cut)
        assert final.shape == (32, self.cfg["prompt_limit"])
        assert np.all(np.diff(np.sort(final, axis=-1), axis=-1) > 0)
        assert np.array_equal(final[:, -32:], raw[0, :, -32:])
        evicted = check_lowest_mask(raw[0], final, self.gold, self.item.cut)
        self.evictions.update(np.packbits(evicted, axis=-1).tobytes())
        for name, ids in (("original", raw[0]), ("corrected", final), ("defective", old)):
            self.prefix_counts[name] += summarize_prefix(ids, self.prefix)
        if self.whole or self.partial:
            spans = self.geometry["gold_spans"]
            for lo, hi in spans:
                assert np.all(((lo <= final) & (final < hi)).sum(-1) == hi - lo)
            # Reconstruct the two published selectors on the same raw ranks, solely for audit.
            prior = whole_from_value(old, *spans[0], self.item.cut) if self.whole else old
            x4 = restore_prefix(prior, self.prefix, self.item.cut, spans)
            for key, ids in (("whole_or_document", prior), ("x4", x4)):
                self.hashes[key].update(ids.astype("<i4").tobytes())
            counts = []
            for original, first, final_x4 in zip(raw[0], old, x4, strict=True):
                wrong = original[original != first]
                absent = wrong[~np.isin(wrong, final_x4)]
                counts.append([len(wrong), len(absent),
                               *(np.count_nonzero(self.distractor[wrong] & bit) for bit in (1, 2, 4)),
                               *(np.count_nonzero(self.distractor[absent] & bit) for bit in (1, 2, 4))])
            self.high_counts.append(counts)
        return torch.as_tensor(final, device=choices.device).unsqueeze(0)

    def run(self, tokenizer, cap):
        rec, trace = super().run(tokenizer, cap)
        assert len(self.original) == 36
        assert all(self.selected[i] is self.position_sets[i] for i in range(36))
        assert all(s["prompt_per_layer_head"] == 1920 and s["generated_per_layer_head"] == j
                   for j, s in enumerate(rec["steps"]))
        raw_hash = digest_layers(self.original)
        if self.history:
            assert raw_hash == self.history["original_selection_sha256"]
            if self.evidence_arm == "snap_gold":
                assert self.hashes["defective"].hexdigest() == self.history["value_or_document_gold_sha256"]
        if self.high_counts:
            assert self.hashes["whole_or_document"].hexdigest() == self.history["whole_or_document_gold_sha256"]
            assert self.hashes["x4"].hexdigest() == self.history["x4_selection_sha256"]
            counts = np.asarray(self.high_counts, dtype=np.uint16)
            assert counts.shape == (36, 32, 8)
            assert counts[:, :, 0].sum() == int(self.history["high_rank_evictions"])
            if self.whole:
                assert counts[:, :, 2:4].sum() == int(self.history["distractor_key_or_value"])
            else:
                assert counts[:, :, 4].sum() == int(self.history["non_gold_document_tokens"])
            np.savez_compressed(self.out / f"{self.pos:03}-historical.npz", counts=counts,
                                fields=["wrong", "still_absent_x4", "wrong_key", "wrong_value", "wrong_doc",
                                        "still_absent_key", "still_absent_value", "still_absent_doc"])
        # Store one independent copy of the ranked Original IDs per task, split and item.
        if self.arm == "snap_gold":
            np.save(self.out / f"{self.pos:03}-original.npy", np.asarray(self.original), allow_pickle=False)
        rec["eviction_audit"] = dict(prefix_end=self.prefix, layer_heads=36 * 32,
                                     raw_sha256=raw_hash, evicted_slots_sha256=self.evictions.hexdigest(),
                                     defective_sha256=self.hashes["defective"].hexdigest(),
                                     prefix_counts={name:dict(zip(("token_hits", "full_heads", "position_zero_heads"),
                                                                  counts.tolist(), strict=True))
                                                    for name, counts in self.prefix_counts.items()})
        return rec, trace


def dispatch(cfg):
    validate(cfg)
    dev = cfg["split"] == "RULER_50_development"
    geometry = {r["pos"]:r for r in json.loads(GEOMETRY.read_bytes())[cfg["task"]]} if dev else {}
    with HISTORICAL.open() as stream:
        historical = {int(r["subset_position"]):r for r in csv.DictReader(stream) if dev and r["task"] == cfg["task"]}
    positions = {identity[1]:int(p) for p, identity in cfg["input_identities"].items()}
    assert len(positions) == len(cfg["input_identities"])
    (Path(cfg["output"]) / "visibility").mkdir()
    from functools import partial
    run(cfg, partial(CorrectedReplay, geometry=geometry, historical=historical, positions=positions))


if __name__ == "__main__":
    cfg = json.loads(Path(sys.argv[1]).read_bytes())
    job = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    try:
        register(cfg, "running", job)
        dispatch(cfg)
    except BaseException as error:
        (Path(cfg["output"]) / "failure.json").write_text(json.dumps(dict(reason=repr(error))) + "\n")
        register(cfg, "failed", job)
        raise
    register(cfg, "official_scored", job)
