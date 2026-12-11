"""Replay the historical Snap selection, then swap in missing prefix positions."""
import hashlib

import numpy as np
import torch

from kv_selection.posthoc_masks import summarize_prefix, whole_from_value
from kv_selection.prefix_masks import restore_prefix
from kv_selection.replay import Replay, exchange


class PrefixReplay(Replay):
    def __init__(self, model, item, arm, cfg, row):
        super().__init__(model, item, arm, cfg)
        self.row = row
        self.original_hash = hashlib.sha256()
        self.control_hash = hashlib.sha256()
        self.original_counts = np.zeros(3, dtype=np.int64)
        self.control_counts = np.zeros(3, dtype=np.int64)
        self.evicted_target_tokens = 0
        self.evicted_target_ids = set()
        self.lost_complete_heads = 0
        self.gold_arm = arm == "snap_gold_prefix"
        self.next_layer = 0

    def prefill(self, module, original, hidden_states, position_embeddings, **kwargs):
        out = super().prefill(module, original, hidden_states, position_embeddings, **kwargs)
        layer = module.layer_idx
        assert layer == self.next_layer
        self.next_layer += 1
        base = self.selected[layer]
        raw = base[0].cpu().numpy()
        end, cut = self.row["prefix_end"], self.item.cut
        self.original_hash.update(raw.astype("<i4").tobytes())
        self.original_counts += summarize_prefix(raw, end)
        spans = []
        prior = raw
        if self.gold_arm:
            spans = self.row["gold_spans"]
            qa = self.cfg["task"] == "qa_1"
            assert cut == self.row["cut"]
            value = exchange(base, self.item, "snap_gold", self.cfg["seed"] + layer, allow_partial=qa, historical=True)
            prior = value[0].cpu().numpy()
            if not qa:
                prior = whole_from_value(prior, *spans[0], cut)
        self.control_hash.update(prior.astype("<i4").tobytes())
        self.control_counts += summarize_prefix(prior, end)
        selected = restore_prefix(prior, end, cut, spans)
        expected_shape = (32, self.cfg["prompt_limit"])
        assert selected.shape == prior.shape == raw.shape == expected_shape
        assert np.all(np.diff(np.sort(selected, axis=-1), axis=-1) > 0)
        assert np.all(selected[:, -32:] == np.arange(self.n - 32, self.n))
        assert np.all((selected < end).sum(axis=-1) == end)
        for lo, hi in spans:
            assert np.all(((prior >= lo) & (prior < hi)).sum(axis=-1) == hi - lo)
            assert np.all(((selected >= lo) & (selected < hi)).sum(axis=-1) == hi - lo)
        if not self.gold_arm:
            # Score the completed intervention against labels; selection never reads them.
            target, = (s for s in self.item.spans if s["role"] == "target")
            lo, hi = target["start"], target["end"]
            in_target = (lo <= prior) & (prior < hi)
            removed = prior[in_target & (prior != selected)]
            self.evicted_target_tokens += removed.size
            self.evicted_target_ids.update(removed.tolist())
            before = in_target.sum(axis=-1) == hi-lo
            after = ((lo <= selected) & (selected < hi)).sum(axis=-1) == hi-lo
            self.lost_complete_heads += int((before & ~after).sum())
        self.selected[layer] = torch.from_numpy(selected).to(base.device).unsqueeze(0)
        return out

    def observe(self, compute):
        info = super().observe(compute)
        assert self.next_layer == 36 and len(self.position_sets) == 36
        assert all(mask is self.selected[i] for i, mask in self.position_sets.items())
        return info

    def audit(self, record, anchor):
        raw_hash = self.original_hash.hexdigest()
        prior_hash = self.control_hash.hexdigest()
        assert raw_hash == anchor["steps"][0]["selection_sha256"]
        assert prior_hash == (self.row["snap_selection_sha256"] if self.gold_arm else raw_hash)
        for step, s in enumerate(record["steps"]):
            assert (s["sparse_layers"], s["query_heads"], s["prompt_per_layer_head"],
                    s["generated_per_layer_head"]) == (36, 32, 1920, step)
            assert s["total_per_layer_head"] == 1920 + step <= 2048
        _, complete, sink = self.original_counts.tolist()
        result = dict(snap_correct_sha256=raw_hash, control_sha256=prior_hash,
                      prefix_tokens=self.row["prefix_end"], prefix_full=1.0, layer_heads=36 * 32,
                      snap_correct_full_heads=complete, snap_correct_sink_heads=sink,
                      control_prefix_token_hits=int(self.control_counts[0]),
                      control_full_heads=int(self.control_counts[1]), control_sink_heads=int(self.control_counts[2]),
                      evicted_target_token_slots=self.evicted_target_tokens,
                      evicted_target_position_ids=sorted(self.evicted_target_ids),
                      distinct_evicted_target_positions=len(self.evicted_target_ids),
                      heads_losing_complete_target=self.lost_complete_heads)
        if self.gold_arm:
            result.update(gold_full=1.0, gold_tokens=self.row["gold_count"],
                          other_prompt_tokens=1920 - self.row["gold_count"])
        return result
