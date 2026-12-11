"""CPU regression checks for both final prefix interventions."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

from campaign import ROOT
import sys
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native")]
from kv_selection.prefix_masks import restore_prefix
from kv_selection.replay import Replay
from prefix_replay import PrefixReplay


class PrefixSwaps(unittest.TestCase):
    def test_lowest_remaining_slots_per_head(self):
        ids = np.array([[2, 9, 4, 6, 0, 7, 5, 10, 19, 20],
                        [1, 0, 2, 9, 4, 7, 3,  5, 19, 20]])
        result = restore_prefix(ids, 4, 18, [(5, 6)])
        np.testing.assert_array_equal(result[0], [2, 9, 4, 6, 0, 3, 5, 1, 19, 20])
        np.testing.assert_array_equal(result[1], ids[1])
        np.testing.assert_array_equal(restore_prefix(ids, 4, 18)[0], [2, 9, 4, 6, 0, 7, 3, 1, 19, 20])
        with self.assertRaises(ValueError):
            restore_prefix(ids, 4, 18, [(4, 18)])

    def test_prefill_both_gold_units_and_correct(self):
        rng = np.random.default_rng(42)
        n, cut, end = 3100, 3000, 24
        doc = (777, 817)
        base = np.stack([np.r_[rng.choice(cut, 1888, replace=False), np.arange(n-32, n)] for _ in range(32)])
        cfg = dict(seed=42, quest_default_page=8, prompt_limit=1920)
        for task, arm in (("qa_1", "snap_gold_prefix"), ("niah_multikey_3", "snap_gold_prefix"),
                          ("niah_single_3", "snap_correct_prefix"), ("niah_multikey_3", "snap_correct_prefix")):
            target = doc if task == "qa_1" else (790, 795)
            item = SimpleNamespace(ids=range(n), cut=cut, spans=[dict(role="target", start=target[0], end=target[1])])
            row = dict(cut=cut, prefix_end=end, gold_spans=[doc])
            replay = PrefixReplay(None, item, arm, dict(cfg, task=task), row)

            def original(obj, mod, *args, **kwargs):
                obj.selected[mod.layer_idx] = torch.from_numpy(base.copy())[None]
                return "dense"
            with patch.object(Replay, "prefill", original):
                for layer in range(2):
                    self.assertEqual(replay.prefill(SimpleNamespace(layer_idx=layer), None, None, None), "dense")
                    selected = replay.selected[layer][0].numpy()
                    self.assertEqual(selected.shape, base.shape)
                    self.assertTrue(np.all(np.diff(np.sort(selected, axis=-1), axis=-1) > 0))
                    np.testing.assert_array_equal(selected[:, -32:], base[:, -32:])
                    self.assertTrue(np.all((selected < end).sum(axis=-1) == end))
                    if arm == "snap_gold_prefix":
                        self.assertTrue(np.all(((selected >= doc[0]) & (selected < doc[1])).sum(axis=-1) == doc[1]-doc[0]))

    def test_x5_scores_lost_target_only_after_blind_selection(self):
        n, cut = 4000, 3900
        base = np.tile(np.r_[np.arange(3, 1891), np.arange(n-32, n)], (32, 1))
        base[0, 0] = 0
        base[1, -33] = 3010
        item = SimpleNamespace(ids=range(n), cut=cut, spans=[dict(role="target", start=1889, end=1891)])
        replay = PrefixReplay(None, item, "snap_correct_prefix",
                              dict(task="niah_single_3", quest_default_page=8, prompt_limit=1920),
                              dict(prefix_end=1))
        def original(obj, mod, *args, **kwargs):
            obj.selected[mod.layer_idx] = torch.from_numpy(base.copy())[None]
        with patch.object(Replay, "prefill", original):
            replay.prefill(SimpleNamespace(layer_idx=0), None, None, None)
        self.assertEqual(replay.evicted_target_tokens, 30)
        self.assertEqual(replay.evicted_target_ids, {1890})
        self.assertEqual(replay.lost_complete_heads, 30)
        self.assertTrue(np.array_equal(replay.selected[0][0].numpy(), restore_prefix(base, 1, cut)))


if __name__ == "__main__":
    unittest.main()
