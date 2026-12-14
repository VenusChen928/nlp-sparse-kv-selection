import torch

from quest.common.metadata import (
    QuestMetadata,
    build_page_means,
    build_page_extrema,
    gather_gqa_kv,
    exact_rerank_pages,
    grouped_quest_page_scores,
    grouped_mean_page_scores,
    selected_token_indices,
)
from quest.common.page_policy import quest_page_scores


def test_incremental_metadata_matches_full_rebuild():
    keys = torch.tensor([[[[1.0], [-2.0], [3.0], [4.0], [-5.0]]]])
    metadata = QuestMetadata.from_keys(keys[..., :3, :], page_size=2)
    metadata.append(keys[..., 3:4, :])
    metadata.append(keys[..., 4:5, :])
    expected_min, expected_max = build_page_extrema(keys, page_size=2)
    assert torch.equal(metadata.page_min, expected_min)
    assert torch.equal(metadata.page_max, expected_max)


def test_incremental_mean_metadata_matches_full_rebuild():
    keys = torch.tensor([[[[1.0], [-2.0], [3.0], [4.0], [-5.0]]]])
    metadata = QuestMetadata.from_keys(keys[..., :3, :], page_size=2, maintain_mean=True)
    metadata.append(keys[..., 3:4, :])
    metadata.append(keys[..., 4:5, :])
    assert torch.equal(metadata.page_mean, build_page_means(keys, page_size=2))


def test_grouped_mean_scores_match_page_means():
    keys = torch.tensor([[[[1.0], [3.0], [-2.0], [4.0]]]])
    query = torch.tensor([[[[2.0]], [[-1.0]]]])
    metadata = QuestMetadata.from_keys(keys, page_size=2, maintain_mean=True)
    scores = grouped_mean_page_scores(query, metadata)
    assert torch.equal(scores, torch.tensor([[[4.0, 2.0], [-2.0, -1.0]]]))


def test_grouped_gqa_scores_match_repeated_key_reference():
    keys = torch.tensor([[[[1.0], [3.0], [-2.0], [4.0]], [[-1.0], [2.0], [5.0], [0.0]]]])
    query = torch.tensor([[[[1.0]], [[-1.0]], [[2.0]], [[-2.0]]]])
    metadata = QuestMetadata.from_keys(keys, page_size=2)
    grouped = grouped_quest_page_scores(query, metadata)
    repeated = keys[:, :, None].expand(-1, -1, 2, -1, -1).reshape(1, 4, 4, 1)
    reference = quest_page_scores(query, repeated, page_size=2)
    assert torch.equal(grouped, reference)


def test_gqa_gather_uses_each_query_heads_own_indices():
    states = torch.tensor([[[[10.0], [11.0], [12.0]], [[20.0], [21.0], [22.0]]]])
    indices = torch.tensor([[[0, 2], [1, 0], [2, 1], [0, 1]]])
    gathered = gather_gqa_kv(states, indices)
    assert torch.equal(gathered[..., 0], torch.tensor([[[10.0, 12.0], [11.0, 10.0],
                                                          [22.0, 21.0], [20.0, 21.0]]]))


def test_partial_final_page_indices_are_masked():
    pages = torch.tensor([[[0, 2]]])
    indices, valid = selected_token_indices(pages, page_size=2, sequence_length=5)
    assert indices.tolist() == [[[0, 1, 4, 4]]]
    assert valid.tolist() == [[[True, True, True, False]]]


def test_exact_rerank_filters_extrema_false_positive_and_keeps_last_page():
    keys = torch.tensor([[[[2.0, 2.0], [0.0, 0.0],
                           [3.0, 0.0], [0.0, 3.0],
                           [0.1, 0.1]]]])
    query = torch.tensor([[[[1.0, 1.0]]]])
    candidates = torch.tensor([[[1, 0, 2]]])
    selected = exact_rerank_pages(
        query, keys, candidates, page_size=2, final_page_budget=2,
        min_pages=1, always_keep_last_page=True,
    )
    assert selected.tolist() == [[[0, 2]]]
