"""Independent score-based oracles for E5 and its instrumentation (CPU)."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np
import torch

from campaign import ROOT
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native")]
from kv_selection.replay import Replay, exchange
from kv_selection.posthoc_masks import whole_from_value
from snapkv.common.policy import select_snapkv_indices
from worker import CorrectedReplay, check_lowest_mask


def item(gold, cut=64):
    return SimpleNamespace(cut=cut, spans=[dict(role="target", start=p, end=p+1) for p in gold])


def select_by_votes(scores, k):
    ranked = select_snapkv_indices(torch.as_tensor(scores), k)
    tail = torch.tensor([64, 65]).expand(*ranked.shape[:-1], -1)
    return torch.cat([ranked, tail], dim=-1)


def expected_evictions(old, scores, gold, amount):
    eligible = [int(p) for p in old if p < 64 and p not in gold]
    return set(sorted(eligible, key=lambda p: scores[p])[:amount])


class RankedExchange(unittest.TestCase):
    def test_real_selector_scores_govern_evictions_for_gold_and_random(self):
        rng = np.random.default_rng(72)
        scores = np.array([rng.permutation(64) for _ in range(8)])[None, ...]
        base = select_by_votes(scores, 30)
        gold = {0, 1, 4, 7, 12, 23}
        old_ids = base.clone()
        gold_out = exchange(base, item(gold), "snap_gold", 42)
        rand_out = exchange(base, item(gold), "snap_random", 42)
        self.assertTrue(torch.equal(rand_out, exchange(base, item(gold), "snap_random", 42)))
        self.assertTrue(torch.equal(base, old_ids))
        for i, (raw, filled, rand) in enumerate(zip(base[0].tolist(), gold_out[0].tolist(), rand_out[0].tolist())):
            missing = gold - set(raw)
            lowest = expected_evictions(raw, scores[0, i], gold, len(missing))
            self.assertEqual(set(raw) - set(filled), lowest)
            self.assertEqual(set(raw) - set(rand), lowest)
            self.assertEqual(set(filled) - set(raw), missing)
            self.assertFalse((set(rand) - set(raw)) & gold)
            self.assertEqual(len(set(rand)), len(raw))
            self.assertEqual(filled[-2:], raw[-2:])
            self.assertEqual(rand[-2:], raw[-2:])

    def test_opening_positions_can_be_high_or_genuinely_low(self):
        for opening_score in (7, 2):
            scores = np.full((1, 1, 64), -20)
            scores[0, 0, [0, 1, 2, 20, 21, 22]] = [opening_score, 10, 9, 6, 5, 4]
            base = select_by_votes(scores, 6)
            for arm in ("snap_gold", "snap_random"):
                replay = Replay.__new__(Replay)
                replay.arm, replay.item, replay.cfg = arm, item([61]), {"seed": 42}
                result = replay.transform_selection(base, 0)[0, 0].tolist()
                prefix_seen = set(range(3)).issubset(result)
                self.assertEqual(0 in result, opening_score == 7)
                self.assertEqual(prefix_seen, opening_score == 7)

    def test_zero_missing_tail_and_partial_fit(self):
        base = torch.tensor([[[0, 3, 4, 64, 65]]])
        self.assertTrue(torch.equal(exchange(base, item([3]), "snap_gold", 0), base))
        self.assertTrue(torch.equal(exchange(base, item([3, 64]), "snap_gold", 0, allow_partial=True), base))
        filled = exchange(base, item([3, 8, 9, 10, 64]), "snap_gold", 0, allow_partial=True)
        self.assertEqual(set(filled[0, 0].tolist()), {3, 8, 9, 64, 65})

    def test_nested_whole_sentence_drops_lowest_non_sentence_set(self):
        # The initially lowest slot is already in the sentence and is restored by stage two.
        scores = np.full((1, 1, 64), -10)
        scores[0, 0, [0, 1, 2, 10, 40, 41, 42, 11]] = np.arange(8, 0, -1)
        base = select_by_votes(scores, 8)
        value_first = exchange(base, item([12]), "snap_gold", 42)[0].numpy()
        self.assertNotIn(11, value_first[0])
        whole = whole_from_value(value_first, 10, 14, 64)[0]
        original = base[0, 0].tolist()
        sentence = set(range(10, 14))
        self.assertTrue(sentence.issubset(whole))
        self.assertEqual(set(original) - set(whole),
                         expected_evictions(original, scores[0, 0], sentence, len(sentence - set(original))))
        self.assertEqual(len(set(whole)), len(original))

    def test_ties_and_archived_high_end_rule(self):
        scores = np.zeros((1, 1, 64))
        scores[0, 0, :3] = 10
        base = select_by_votes(scores, 9)
        missing, = [i for i in range(64) if i not in base][:1]
        old = exchange(base, item([missing]), "snap_gold", 42, historical=True)
        new = exchange(base, item([missing]), "snap_gold", 42)
        self.assertEqual(int(old[0, 0, 0]), missing)
        self.assertEqual(int(new[0, 0, -3]), missing)
        self.assertEqual(scores[0, 0, base[0, 0, -3]], 0)

    def test_campaign_entry_point_with_ranked_cpu_tensor(self):
        n, cut = 4050, 4000
        raw = np.tile(np.r_[np.arange(1888), np.arange(n-32, n)], (1, 32, 1))
        # Some original heads already contain part of the evidence.
        raw[0, :8, 1879] = 2099
        raw[0, :16, 12] = 2104
        raw[0, 16:, 0] = 3300
        source = SimpleNamespace(ids=range(n), cut=cut,
                                 spans=[dict(role="target", start=2100, end=2105),
                                        dict(role="distractor_key", start=0, end=2)],
                                 audit=dict(input_sha256="item", generation_prompt_sha256="prompt", prefix_end=3))
        basic = dict(seed=42, quest_default_page=8, output=".", prompt_limit=1920)
        geom = {0:dict(input_sha256="item", prompt_sha256="prompt", cut=cut, prefix_end=3,
                       gold_spans=[(2099, 2107)])}
        for arm in ("snap_gold", "snap_random", "snap_gold_needle"):
            selector = CorrectedReplay(None, source, arm, basic, None, geometry=geom, historical={}, positions={"item":0})
            result = selector.transform_selection(torch.from_numpy(raw), 0)
            self.assertEqual(result.shape, raw.shape)
            self.assertTrue(np.all(selector.prefix_counts["corrected"] >= selector.prefix_counts["original"]))
            if arm == "snap_gold_needle":
                self.assertEqual(len(selector.high_counts[0]), 32)
                self.assertTrue(all(row[2] >= 1 for row in selector.high_counts[0]))
        legacy = exchange(torch.from_numpy(raw), source, "snap_gold", 42, historical=True)
        with self.assertRaisesRegex(ValueError, "lowest eligible"):
            check_lowest_mask(raw[0], legacy[0].numpy(), np.arange(2100, 2105), cut)


if __name__ == "__main__":
    unittest.main()
