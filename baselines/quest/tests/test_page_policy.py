import torch

from quest.common.page_policy import quest_page_mask, quest_page_scores, resolve_page_plan
from quest.common.generation import resolve_prompt_partition
from quest.common.prompt_partition import (
    prepare_marker_partition,
)


def test_resolve_fixed_budget_to_whole_pages():
    page16 = resolve_page_plan(4097, page_size=16, token_budget=2048)
    page8 = resolve_page_plan(4097, page_size=8, token_budget=2048)
    assert (page16.page_budget, page16.selected_token_capacity) == (128, 2048)
    assert (page8.page_budget, page8.selected_token_capacity) == (256, 2048)


def test_prompt_partition_keeps_full_token_count_and_locks_axis():
    assert resolve_prompt_partition(4096, "full_prefill", 0) == (4096, 0)
    assert resolve_prompt_partition(4096, "question_sparse", 128) == (3968, 128)
    assert resolve_prompt_partition(64, "question_sparse", 128) == (1, 63)


def test_marker_partition_tokenizes_once_and_starts_at_question():
    class CharacterTokenizer:
        def __call__(self, text, **kwargs):
            ids = torch.arange(len(text), dtype=torch.long).unsqueeze(0)
            result = {"input_ids": ids, "attention_mask": torch.ones_like(ids)}
            if kwargs.get("return_offsets_mapping"):
                result["offset_mapping"] = torch.tensor(
                    [[[index, index + 1] for index in range(len(text))]]
                )
            return result

    prompt = "context\nQuestion: short? scaffold answer-prefix"
    encoded, dense_tokens, metadata = prepare_marker_partition(
        tokenizer=CharacterTokenizer(), prompt_text=prompt, dataset="qa_1"
    )
    assert encoded["input_ids"].shape[-1] == len(prompt)
    assert dense_tokens == prompt.rfind("\nQuestion:")
    assert metadata["question_sparse_window_tokens_actual"] == len(prompt) - dense_tokens
    assert metadata["prompt_tokenization_policy"] == "whole_prompt_once_with_offsets"


def test_sign_aware_bound_matches_pagewise_coordinate_extrema():
    q = torch.tensor([[[[2.0, -3.0]]]])
    k = torch.tensor([[[[1.0, 5.0], [4.0, 2.0], [-2.0, -1.0], [3.0, 6.0]]]])
    scores = quest_page_scores(q, k, page_size=2)
    assert torch.equal(scores, torch.tensor([[[2.0, 9.0]]]))


def test_mask_selects_best_page_and_always_last():
    q = torch.tensor([[[[1.0]]]])
    k = torch.tensor([[[[9.0], [8.0], [1.0], [0.0], [-4.0], [-5.0]]]])
    mask, pages = quest_page_mask(q, k, page_size=2, page_budget=2, min_pages=1)
    assert set(pages.flatten().tolist()) == {0, 2}
    assert mask.flatten().tolist() == [True, True, False, False, True, True]


def test_multihead_broadcast_and_partial_page_padding():
    q = torch.tensor([[[[1.0]], [[-1.0]]]])
    k = torch.tensor([[[[-5.0], [-4.0], [-3.0]], [[5.0], [4.0], [3.0]]]])
    scores = quest_page_scores(q, k, page_size=2)
    assert scores.shape == (1, 2, 2)
    assert torch.equal(scores, torch.tensor([[[-4.0, -3.0], [-4.0, -3.0]]]))
