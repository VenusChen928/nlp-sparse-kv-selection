"""Independent score-order checks through the selector used by the worker."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"src"))
from masks import masks, check


class FinalPrefixTest(unittest.TestCase):
    def test_prefix_swaps_preserve_gold_tail_and_best_eligible_scores(self):
        rng = np.random.default_rng(81)
        cut, n, end = 2100, 2190, 31
        votes = rng.random((32,cut))
        raw = np.column_stack((np.argsort(-votes,axis=1)[:,:1888],
                               np.broadcast_to(np.arange(n-32,n),(32,32))))
        for value in ([100,180], [115,140]):
            row = dict(cut=cut,n=n,prefix_end=end,snap_width=1920,value_span=value,gold_spans=[[100,180]])
            start, final = masks(raw,row)
            check(raw,start,final,row)
            for head, before, after in zip(votes,start,final,strict=True):
                old, new = set(before), set(after)
                gold = set(range(100,180))
                fixed = gold | set(range(end)) | set(range(n-32,n))
                missing = set(range(end)) - old
                self.assertEqual(new-old,missing)
                self.assertEqual(old-new,set(sorted(old-fixed,key=lambda p:head[p])[:len(missing)]))
                self.assertTrue(fixed.issubset(new))
                self.assertEqual(len(new),1920)


if __name__ == "__main__":
    unittest.main()
