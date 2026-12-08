from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import math
import time

import torch

from quest.common.page_policy import QuestPagePlan
from quest.common.qwen3_quest import (
    enable_qwen3_quest_attention,
    initialize_qwen3_quest_metadata,
    qwen3_quest_metadata_bytes,
)
from RULER.pred_pipeline.inference import (
    cuda_memory_gib, first_model_device, maybe_sync_cuda, reset_cuda_peak_memory,
    safe_slug, utc_timestamp, write_text,
)


def resolve_prompt_partition(
    input_tokens: int,
    prompt_decode_axis: str,
    question_sparse_window_tokens: int,
) -> tuple[int, int]:
    """Return dense-prefix and sparse-suffix lengths without changing tokens."""
    if input_tokens <= 0:
        raise ValueError("input_tokens must be positive")
    if prompt_decode_axis == "full_prefill":
        if question_sparse_window_tokens != 0:
            raise ValueError("full_prefill requires question_sparse_window_tokens=0")
        return input_tokens, 0
    if prompt_decode_axis != "question_sparse":
        raise ValueError(f"Unsupported prompt_decode_axis={prompt_decode_axis!r}")
    if question_sparse_window_tokens <= 0:
        raise ValueError("question_sparse requires a positive suffix window")
    sparse_tokens = min(question_sparse_window_tokens, input_tokens - 1)
    if sparse_tokens <= 0:
        raise ValueError("question_sparse requires at least two prompt tokens")
    return input_tokens - sparse_tokens, sparse_tokens


def run_quest_case(
    *, model: torch.nn.Module, tokenizer: Any, encoded: Dict[str, torch.Tensor],
    prompt_text: str, plan: QuestPagePlan, output_dir: Path, run_id: str,
    case_name: str, model_name: str, torch_dtype: str, attn_implementation: str,
    max_new_tokens: int, subset: str, context_length_target: int,
    skip_layers: int, min_pages: int, simulation_backend: str,
    page_estimator: str = "quest_extrema",
    recall_multiplier: int = 1,
    prompt_decode_axis: str, question_sparse_window_tokens: int,
    dense_prefill_tokens_override: Optional[int] = None,
    prompt_partition_fields: Optional[Dict[str, Any]] = None,
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    input_ids = encoded["input_ids"].to(first_model_device(model))
    input_tokens = int(input_ids.shape[-1])
    if dense_prefill_tokens_override is None:
        dense_prefill_tokens, question_sparse_tokens = resolve_prompt_partition(
            input_tokens, prompt_decode_axis, question_sparse_window_tokens
        )
    else:
        dense_prefill_tokens = dense_prefill_tokens_override
        if dense_prefill_tokens <= 0 or dense_prefill_tokens >= input_tokens:
            raise ValueError("dense prefill override must leave a non-empty prompt suffix")
        question_sparse_tokens = input_tokens - dense_prefill_tokens
    dense_input_ids = input_ids[:, :dense_prefill_tokens]
    question_input_ids = input_ids[:, dense_prefill_tokens:]
    text_dir = output_dir / "texts" / run_id
    slug = safe_slug(case_name)
    prompt_path = write_text(text_dir / f"{slug}.prompt.txt", prompt_text)
    enable_qwen3_quest_attention(model, page_size=plan.page_size,
                                 page_budget=plan.page_budget,
                                 skip_layers=skip_layers, min_pages=min_pages,
                                 backend=simulation_backend, page_estimator=page_estimator,
                                 recall_multiplier=recall_multiplier)
    with torch.inference_mode():
        reset_cuda_peak_memory(); maybe_sync_cuda(); prefill_start = time.perf_counter()
        outputs = model(
            input_ids=dense_input_ids, attention_mask=torch.ones_like(dense_input_ids),
            use_cache=True, logits_to_keep=1,
        )
        cache = outputs.past_key_values
        metadata_bytes_after_dense_prefix = (
            initialize_qwen3_quest_metadata(model, cache)
            if simulation_backend == "metadata_gather" else 0
        )
        maybe_sync_cuda(); prefill_latency = time.perf_counter() - prefill_start
        maybe_sync_cuda(); question_start = time.perf_counter()
        for suffix_position in range(question_sparse_tokens):
            suffix_token = question_input_ids[:, suffix_position:suffix_position + 1]
            past_len = int(cache.get_seq_length())
            position = torch.tensor([[past_len]], device=input_ids.device)
            outputs = model(
                input_ids=suffix_token,
                attention_mask=torch.ones(
                    (1, past_len + 1), dtype=torch.long, device=input_ids.device
                ),
                past_key_values=cache,
                position_ids=position,
                cache_position=position[0],
                use_cache=True,
                logits_to_keep=1,
            )
            cache = outputs.past_key_values
        maybe_sync_cuda(); question_sparse_latency = time.perf_counter() - question_start
        maybe_sync_cuda(); decode_start = time.perf_counter()
        generated = []
        next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)
        for step in range(max_new_tokens):
            generated.append(next_token[0].detach())
            if int(next_token.item()) == int(tokenizer.eos_token_id) or step == max_new_tokens - 1:
                break
            past_len = int(cache.get_seq_length())
            position = torch.tensor([[past_len]], device=input_ids.device)
            outputs = model(
                input_ids=next_token, attention_mask=torch.ones((1, past_len + 1), dtype=torch.long,
                                                                 device=input_ids.device),
                past_key_values=cache, position_ids=position, cache_position=position[0],
                use_cache=True, logits_to_keep=1,
            )
            cache = outputs.past_key_values
            next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)
        generated_ids = (torch.cat(generated) if generated else
                         torch.empty((0,), dtype=torch.long, device=input_ids.device))
        maybe_sync_cuda(); decode_latency = time.perf_counter() - decode_start
        metadata_bytes = (
            qwen3_quest_metadata_bytes(model)
            if simulation_backend == "metadata_gather" else 0
        )
    text = tokenizer.decode(generated_ids, skip_special_tokens=True)
    generated_path = write_text(text_dir / f"{slug}.generated.txt", text)
    selected_pages = min(math.ceil((input_ids.shape[-1] + generated_ids.shape[-1]) / plan.page_size),
                         max(min_pages, plan.page_budget))
    record = {
        "timestamp_utc": utc_timestamp(), "run_id": run_id, "benchmark_name": "RULER",
        "subset": subset, "case_name": case_name, "model_name": model_name,
        "model_dtype": torch_dtype, "attn_implementation": attn_implementation,
        "method": "QuestSimulation", "quest_variant": simulation_backend,
        "page_estimator": page_estimator,
        "recall_multiplier": recall_multiplier,
        "rerank_score": "exact_token_qk_max" if page_estimator == "extrema_exact_rerank" else None,
        "mechanism_fidelity": "official_query_aware_page_selection_simulation",
        "official_reference_revision": "01c1623bf9395009520874e989e29f683203b357",
        "input_tokens": input_tokens, "output_tokens": int(generated_ids.shape[-1]),
        "max_new_tokens": max_new_tokens, "page_size": plan.page_size,
        "page_budget": plan.page_budget, "token_budget_requested": plan.token_budget_requested,
        "cache_capacity_requested": None,
        "compression_ratio_requested": None,
        "active_budget": min(input_tokens, max(min_pages, plan.page_budget) * plan.page_size),
        "cache_capacity_actual": int(cache.get_seq_length()),
        "budget_mode": plan.budget_mode, "retention_ratio_requested": plan.retention_ratio_requested,
        "attention_token_capacity": min(input_tokens, max(min_pages, plan.page_budget) * plan.page_size),
        "attention_retention_ratio_actual": round(
            min(input_tokens, max(min_pages, plan.page_budget) * plan.page_size)
            / input_tokens, 6),
        "full_kv_retained": True,
        "prompt_decode_axis": prompt_decode_axis,
        "prefill_attention_mode": "standard_qwen3_dense",
        "dense_prefix_attention_mode": "standard_qwen3_dense",
        "dense_prefill_tokens": dense_prefill_tokens,
        "question_sparse_boundary_policy": (
            "fixed_tail_tokens" if prompt_decode_axis == "question_sparse" else "none"
        ),
        "question_sparse_window_tokens_requested": question_sparse_window_tokens,
        "question_sparse_window_tokens_actual": question_sparse_tokens,
        "question_sparse_start_position": (
            dense_prefill_tokens if question_sparse_tokens else None
        ),
        "question_suffix_attention_mode": (
            f"quest_{simulation_backend}_pytorch" if question_sparse_tokens else "none"
        ),
        "question_suffix_includes_chat_generation_scaffold": bool(question_sparse_tokens),
        "question_suffix_includes_answer_prefix": bool(question_sparse_tokens),
        "full_kv_retained_positions_after_generation": int(cache.get_seq_length()),
        "decode_attention_mode": f"quest_{simulation_backend}_pytorch",
        "simulation_backend": simulation_backend,
        "page_metadata_maintained": simulation_backend == "metadata_gather",
        "page_metadata_bytes_after_dense_prefix": metadata_bytes_after_dense_prefix,
        "page_metadata_bytes": metadata_bytes,
        "gqa_metadata_granularity": "kv_head" if simulation_backend == "metadata_gather" else None,
        "topk_granularity": "query_head",
        "exact_attention_execution": "selected_kv_gather" if simulation_backend == "metadata_gather" else "dense_mask",
        "selection_granularity": "layer_head_query_page", "skip_dense_layers": skip_layers,
        "dense_layers_outside_sparse_attention_budget": skip_layers,
        "minimum_selected_pages": min_pages, "last_page_always_selected": True,
        "selected_pages_at_prompt_length": selected_pages,
        "prefill_logits_to_keep": 1,
        "first_generated_token_from_full_prefill_logits": prompt_decode_axis == "full_prefill",
        "first_generated_token_source": (
            "full_prefill_final_logits"
            if prompt_decode_axis == "full_prefill"
            else "final_question_sparse_logits"
        ),
        "prefill_latency_sec": round(prefill_latency, 6),
        "dense_prefill_latency_sec": round(prefill_latency, 6),
        "question_sparse_latency_sec": round(question_sparse_latency, 6),
        "decode_latency_sec": round(decode_latency, 6),
        "kernel_speedup_claimable": False,
        "total_generate_latency_sec": round(
            prefill_latency + question_sparse_latency + decode_latency, 6
        ),
        "prompt_text_path": prompt_path, "generated_text_path": generated_path, **cuda_memory_gib(),
    }
    if prompt_partition_fields: record.update(prompt_partition_fields)
    if extra_fields: record.update(extra_fields)
    return record
