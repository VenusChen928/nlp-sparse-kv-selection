"""Check inherited evictions, within-sentence reentry and protected slots on CPU."""
import unittest
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import torch
from worker import nested, NeedleReplay

class RestorationTest(unittest.TestCase):
    def test_ranked_nested_removal(self):
        # Old Gold replaced the highest-ranked original token (11) with value 12.
        base = np.array([[11, 62, 10, 55, 32, 18, 90, 91], [32, 10, 11, 12, 13, 74, 90, 91]])
        gold = base.copy()
        gold[0, 0] = 12
        result, extra, restored = nested(base, gold, 10, 14, 90)
        np.testing.assert_array_equal(result, [[12, 62, 10, 55, 13, 11, 90, 91], base[1]])
        np.testing.assert_array_equal(extra, [2, 0])
        np.testing.assert_array_equal(restored, [1, 0])
        np.testing.assert_array_equal(gold[0], [12, 62, 10, 55, 32, 18, 90, 91])

    def test_static_log_dimensions_and_positions(self):
        replay = NeedleReplay.__new__(NeedleReplay)
        replay.arm = "snap_gold"
        replay.bounds = {"sentence": (12, 18), "key": (13, 15), "value": (16, 17)}
        pos = torch.arange(1920).expand(1, 32, -1)
        replay.position_sets = {i: pos for i in range(36)}
        ids = np.broadcast_to(np.arange(1920, dtype="<i4"), (36, 32, 1920))
        rec = {"steps": [{"selection_sha256": hashlib.sha256(ids.tobytes()).hexdigest()}, {}],
               "tokens": [2, 3]}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "item.npz"
            audit = replay.save_visibility(path, rec, rec)
            self.assertTrue(audit["prior_gold_tokens_equal"] and audit["prior_gold_selection_equal"])
            with np.load(path) as data:
                np.testing.assert_array_equal(data["first_original_position_ids"], ids)
                counts = data["key_and_value_visible_tokens"]
                self.assertEqual(counts.shape, (2, 36, 32))
                self.assertTrue((counts == 3).all())

if __name__ == "__main__":
    unittest.main()
