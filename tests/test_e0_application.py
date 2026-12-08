import unittest
from types import SimpleNamespace

import torch
from kv_selection.replay import exchange, mask_or_gather, Replay


class ApplicationTest(unittest.TestCase):
    def test_mask_and_gather_on_per_query_head_sets(self):
        rng = torch.Generator().manual_seed(42)
        k,v = [torch.randn(1,2,23,8,generator=rng) for _ in range(2)]
        q = torch.randn(1,4,1,8,generator=rng)
        pos = torch.tensor([[[1,2,22],[6,4,22],[7,9,22],[0,1,22]]])
        module = SimpleNamespace(num_key_value_groups=2,scaling=8**-.5)
        mask = mask_or_gather(q,k,v,pos,"mask",module)
        gather = mask_or_gather(q,k,v,pos,"gather",module)
        torch.testing.assert_close(mask,gather)

    def test_replacement_matches_evictions_and_protects_tail(self):
        selected = torch.tensor([[[1,3,5,9,10,11],[1,4,7,9,10,11]]])
        item = SimpleNamespace(cut=9,spans=[dict(start=3,end=6,role="target")])
        gold = exchange(selected,item,"snap_gold",42)[0]
        random = exchange(selected,item,"snap_random",42)[0]
        for initial,a,b in zip(selected[0],gold,random):
            old,restored,control = map(lambda t:set(t.tolist()),(initial,a,b))
            self.assertEqual(old-restored,old-control)
            self.assertEqual(len(restored),len(control))
            self.assertTrue({3,4,5} <= restored)
            self.assertFalse((control-old) & {3,4,5})
            self.assertTrue({9,10,11} <= restored & control)

    def test_page_sizes_use_equal_real_slots_for_each_tail_length(self):
        cfg = dict(quest_default_page=8,prompt_limit=48)
        for last in range(1,17):
            length = 64+last
            item = SimpleNamespace(ids=[0]*length)
            key = torch.zeros(1,2,length,8)
            query = torch.ones(1,4,1,8)
            choices = [Replay(None,item,arm,cfg).select_pages(2,query,key)
                       for arm in ("quest8","quest16")]
            self.assertEqual(choices[0].shape,choices[1].shape)
            for pos in choices:
                self.assertLessEqual(pos.shape[-1],48)
                for head in pos[0]:
                    self.assertEqual(head.unique().numel(),len(head))
                    self.assertTrue(set(range(64,length)) <= set(head.tolist()))
