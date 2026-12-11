"""CPU checks of prompt masks, generated positions and the dense layer exception."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import torch
from transformers import Qwen3Config
from transformers.models.qwen3.modeling_qwen3 import Qwen3Attention
from extended import ExtendedReplay
from kv_selection.posthoc_masks import common_mask, selection, summarize_prefix
from kv_selection.replay import Replay


class MasksTest(unittest.TestCase):
    def setUp(self):
        self.row=dict(n=2900, pos=0, prefix_end=20, context_end=2850, gold_spans=[(18,30),(600,640)],
                      snap_width=1920, task_code=0)
        self.fixed=common_mask(self.row)

    def test_gold_and_random(self):
        self.assertEqual(set(self.fixed), set(range(30))|set(range(600,640))|set(range(2868,2900)))
        only=selection(self.row,"snap_g_only",0,32,42)
        self.assertTrue(np.all(only==self.fixed))
        self.assertEqual(summarize_prefix(only,20),(640,32,32))
        for layer in range(36):
            ids=selection(self.row,"snap_g_random",layer,32,42)
            self.assertEqual(ids.shape,(32,1920))
            self.assertTrue((np.diff(np.sort(ids),axis=-1)>0).all())
            self.assertTrue((ids[:,:len(self.fixed)]==self.fixed).all())
            self.assertTrue(((ids[:,len(self.fixed):]>=20)&(ids[:,len(self.fixed):]<2850)).all())
            self.assertEqual(summarize_prefix(ids,20),(640,32,32))
        self.assertFalse(np.array_equal(ids[0],ids[1]))
        self.assertTrue(np.array_equal(ids,selection(self.row,"snap_g_random",35,32,42)))
        self.assertFalse(np.array_equal(ids,selection(self.row,"snap_g_random",34,32,42)))
        with self.assertRaises(ValueError):
            selection(dict(self.row,gold_spans=[(0,2300)]),"snap_g_only",0,32,42)

    def test_decode_routes_only_two_dense_layers(self):
        cfg=dict(quest_default_page=8, prompt_limit=1920, budget=2048, random_seed=42, task="niah_single_3")
        item=SimpleNamespace(ids=[0]*2900)
        obj=ExtendedReplay(None,item,"snap_dense01",cfg,None)
        native=object()
        with patch.object(Replay,"decode",return_value="sparse") as masked:
            for i in range(36):
                result=obj.decode(SimpleNamespace(layer_idx=i),lambda **kw:native,None,None)
                self.assertEqual(result,native if i<2 else "sparse")
            self.assertEqual(masked.call_count,34)
        self.assertEqual(obj.dense_layers,{0,1})

    def test_first_and_later_generated_positions(self):
        from transformers import DynamicCache
        cfg=Qwen3Config(hidden_size=32, intermediate_size=64,num_attention_heads=4,
                        num_key_value_heads=2,head_dim=8,num_hidden_layers=1)
        module=Qwen3Attention(cfg,layer_idx=0).eval()
        replay=ExtendedReplay(None,SimpleNamespace(ids=list(range(64))),"snap_g_only",
                              dict(quest_default_page=8, task="qa_1",random_seed=42),
                              dict(self.row,n=64,prefix_end=3,context_end=22,gold_spans=[(7,9)],snap_width=64))
        hidden=torch.zeros(1,1,32)
        replay.prefill(module,lambda **kw:None,hidden,None)
        self.assertEqual(replay.selected[0].shape,(1,4,37))
        cache=DynamicCache(config=cfg)
        prefix=torch.zeros(1,2,63,8)
        cache.update(prefix,prefix,0)
        embeddings=(torch.ones(1,1,8),torch.zeros(1,1,8))
        with patch("kv_selection.replay.mask_or_gather",side_effect=lambda q,*args:torch.zeros_like(q)) as apply:
            for t in range(3):
                replay.step=t
                replay.decode(module,None,hidden,embeddings,past_key_values=cache,cache_position=torch.tensor([63+t]))
                selected=apply.call_args.args[3][0,0].tolist()
                self.assertEqual(selected, replay.selected[0][0,0].tolist()+list(range(64,64+t)))


if __name__=="__main__":
    unittest.main()
