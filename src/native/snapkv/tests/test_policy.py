import torch

from snapkv.common.policy import (
    compress_prompt_kv,
    pooled_votes,
    resolve_snapkv_plan,
    select_snapkv_indices,
    snapkv_attention_votes,
)


def test_fixed_budget_reserves_observation_window():
    plan = resolve_snapkv_plan(4096, token_budget=2048, window_size=32)
    assert plan.max_capacity_prompt == 2048
    assert plan.prefix_capacity == 2016
    assert plan.cache_capacity_actual == 2048


def test_short_prompt_is_not_compressed():
    plan = resolve_snapkv_plan(100, token_budget=2048, window_size=32)
    assert plan.cache_capacity_actual == 100
    assert plan.max_capacity_prompt == 2048
    assert plan.prefix_capacity == 2016


def test_causal_observation_vote_matches_manual_softmax():
    q = torch.ones(1, 1, 3, 1)
    k = torch.tensor([[[[0.0], [1.0], [2.0]]]])
    votes = snapkv_attention_votes(q, k, window_size=2)
    expected = torch.softmax(torch.tensor([0.0, 1.0]), dim=0)[0]
    expected += torch.softmax(torch.tensor([0.0, 1.0, 2.0]), dim=0)[0]
    assert torch.allclose(votes.flatten(), expected.reshape(1))


def test_pooling_clusters_neighbors_before_topk():
    votes = torch.tensor([[[0.0, 9.0, 8.0, 0.0, 7.0]]])
    pooled = pooled_votes(votes, 3, "avgpool")
    selected = select_snapkv_indices(pooled, 2)
    assert set(selected.flatten().tolist()) == {1, 2}


def test_compression_keeps_head_specific_prefix_and_full_window():
    k = torch.arange(12.0).reshape(1, 2, 6, 1)
    v = k + 100
    indices = torch.tensor([[[1, 3], [0, 2]]])
    ck, cv = compress_prompt_kv(k, v, indices, window_size=2)
    assert ck.shape == (1, 2, 4, 1)
    assert ck[0, 0, :, 0].tolist() == [1, 3, 4, 5]
    assert ck[0, 1, :, 0].tolist() == [6, 8, 10, 11]
    assert torch.equal(cv, ck + 100)
