import unittest

import torch

from streamingLLM.common.cache_policy import (
    compact_start_recent_cache,
    compact_rotated_cache_to_unrotated,
    rerotate_selected_keys,
    rotate_half,
    resolve_cache_plan,
    start_recent_indices,
)


class FakeCache:
    def __init__(self, keys, values):
        self.key_cache = keys
        self.value_cache = values
        self._seen_tokens = keys[0].shape[-2]

    def get_seq_length(self):
        return self.key_cache[0].shape[-2]


class CachePolicyTest(unittest.TestCase):
    def test_start_recent_indices(self):
        self.assertEqual(start_recent_indices(10, 6, 2), [0, 1, 6, 7, 8, 9])
        self.assertEqual(start_recent_indices(6, 6, 2), list(range(6)))

    def test_ratio_plan_uses_official_start_size(self):
        plan = resolve_cache_plan(
            input_tokens=100, start_size=4, compression_ratio=0.5, cache_capacity=None
        )
        self.assertEqual(plan.capacity, 50)
        self.assertEqual(plan.start_size, 4)
        self.assertEqual(plan.recent_size, 46)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            resolve_cache_plan(
                input_tokens=8, start_size=4, compression_ratio=None, cache_capacity=4
            )

    def test_zero_delta_rerotation_is_selection(self):
        keys = torch.randn(1, 2, 5, 8)
        actual = rerotate_selected_keys(keys, range(5), rope_theta=10000.0)
        torch.testing.assert_close(actual, keys)

    def test_compaction_keeps_sink_and_suffix(self):
        keys = torch.arange(10 * 8, dtype=torch.float32).reshape(1, 1, 10, 8)
        values = keys + 1000
        cache = FakeCache([keys.clone()], [values.clone()])
        cache, event = compact_start_recent_cache(
            cache, capacity=6, start_size=2, rope_theta=10000.0, rerotate=False
        )
        expected = torch.tensor([0, 1, 6, 7, 8, 9])
        torch.testing.assert_close(cache.key_cache[0], keys.index_select(-2, expected))
        torch.testing.assert_close(cache.value_cache[0], values.index_select(-2, expected))
        self.assertEqual(event["evicted_tokens"], 4)
        self.assertEqual(cache._seen_tokens, 6)

    def test_postprefill_conversion_recovers_unrotated_selected_keys(self):
        class Rotary(torch.nn.Module):
            def forward(self, x, position_ids):
                dim = x.shape[-1]
                inv = 1.0 / (10000.0 ** (torch.arange(0, dim, 2) / dim))
                freqs = torch.outer(position_ids[0].float(), inv)
                emb = torch.cat((freqs, freqs), dim=-1)
                return emb.cos().unsqueeze(0), emb.sin().unsqueeze(0)

        raw = torch.randn(1, 1, 10, 8)
        positions = torch.arange(10)
        cos, sin = Rotary()(raw, positions.unsqueeze(0))
        rotated = raw * cos.unsqueeze(1) + rotate_half(raw) * sin.unsqueeze(1)
        values = torch.randn_like(raw)
        cache = FakeCache([rotated], [values])
        cache, event = compact_rotated_cache_to_unrotated(
            cache, capacity=6, start_size=2, rotary_emb=Rotary()
        )
        selected = torch.tensor([0, 1, 6, 7, 8, 9])
        torch.testing.assert_close(
            cache.key_cache[0], raw.index_select(-2, selected), rtol=1e-5, atol=1e-5
        )
        self.assertEqual(event["key_conversion"], "absolute_rotated_to_unrotated_once")


if __name__ == "__main__":
    unittest.main()
