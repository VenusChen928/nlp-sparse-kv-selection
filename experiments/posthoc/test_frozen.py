"""Check E2's original Frozen implementation on changing CPU queries."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native")]
import torch
from kv_selection.replay import Replay


class FrozenTest(unittest.TestCase):
    def test_selection_and_tail(self):
        n = 83
        cfg = dict(quest_default_page=8, prompt_limit=32)
        item = SimpleNamespace(ids=[0] * n)
        keys = torch.arange(n, dtype=torch.float32).view(1, 1, n, 1).expand(1, 2, n, 8)
        query = torch.ones(1, 4, 1, 8)
        dyn, frozen = (Replay(None, item, a, cfg) for a in ("quest8", "quest_frozen"))
        first = dyn.select_pages(2, query, keys)
        self.assertTrue(torch.equal(first, frozen.select_pages(2, query, keys)))
        dyn.step = frozen.step = 1
        self.assertTrue(torch.equal(first, frozen.select_pages(2, -query, keys)))
        self.assertFalse(torch.equal(first, dyn.select_pages(2, -query, keys)))
        self.assertTrue(torch.equal(first[0, 0, -3:], torch.arange(80, 83)))


if __name__ == "__main__":
    unittest.main()
