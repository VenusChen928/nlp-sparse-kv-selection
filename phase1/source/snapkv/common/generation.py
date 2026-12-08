from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import time

import torch

from RULER.pred_pipeline.inference import (
    cuda_memory_gib, first_model_device, maybe_sync_cuda, reset_cuda_peak_memory,
    safe_slug, utc_timestamp, write_text,
)
from snapkv.common.policy import SnapKVPlan
from snapkv.common.qwen3_snapkv import enable_qwen3_snapkv_attention, snapkv_cache_lengths


def run_snapkv_case(
    *, model: torch.nn.Module, tokenizer: Any, encoded: Dict[str, torch.Tensor],
    prompt_text: str, plan: SnapKVPlan, output_dir: Path, run_id: str,
    case_name: str, model_name: str, torch_dtype: str, attn_implementation: str,
    max_new_tokens: int, subset: str, context_length_target: int,
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    input_ids = encoded["input_ids"].to(first_model_device(model))
    input_tokens = int(input_ids.shape[-1])
    text_dir = output_dir / "texts" / run_id
    slug = safe_slug(case_name)
    prompt_path = write_text(text_dir / f"{slug}.prompt.txt", prompt_text)
    enable_qwen3_snapkv_attention(
        model, max_capacity_prompt=plan.max_capacity_prompt,
        window_size=plan.window_size, kernel_size=plan.kernel_size, pooling=plan.pooling,
    )
    with torch.inference_mode():
        reset_cuda_peak_memory(); maybe_sync_cuda(); prefill_start = time.perf_counter()
        outputs = model(
            input_ids=input_ids, attention_mask=torch.ones_like(input_ids),
            use_cache=True, logits_to_keep=1,
        )
        cache = outputs.past_key_values
        layer_lengths = snapkv_cache_lengths(cache)
        if not layer_lengths or len(set(layer_lengths)) != 1:
            raise RuntimeError(f"SnapKV layer cache lengths diverged: {layer_lengths}")
        cache_len_after_prefill = layer_lengths[0]
        if cache_len_after_prefill != plan.cache_capacity_actual:
            raise RuntimeError(
                f"SnapKV prompt cache length {cache_len_after_prefill} != expected "
                f"{plan.cache_capacity_actual}"
            )
        maybe_sync_cuda(); prefill_latency = time.perf_counter() - prefill_start
        maybe_sync_cuda(); decode_start = time.perf_counter()
        generated = []
        next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)
        for step in range(max_new_tokens):
            generated.append(next_token[0].detach())
            if int(next_token.item()) == int(tokenizer.eos_token_id) or step == max_new_tokens - 1:
                break
            physical_len = int(cache.get_seq_length())
            logical_position = input_tokens + len(generated) - 1
            position_ids = torch.tensor([[logical_position]], device=input_ids.device)
            cache_position = torch.tensor([physical_len], device=input_ids.device)
            outputs = model(
                input_ids=next_token,
                attention_mask=torch.ones((1, physical_len + 1), dtype=torch.long,
                                          device=input_ids.device),
                past_key_values=cache, position_ids=position_ids,
                cache_position=cache_position, use_cache=True, logits_to_keep=1,
            )
            cache = outputs.past_key_values
            next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)
        generated_ids = (torch.cat(generated) if generated else
                         torch.empty((0,), dtype=torch.long, device=input_ids.device))
        maybe_sync_cuda(); decode_latency = time.perf_counter() - decode_start
    final_layer_lengths = snapkv_cache_lengths(cache)
    if len(set(final_layer_lengths)) != 1:
        raise RuntimeError(f"SnapKV final layer cache lengths diverged: {final_layer_lengths}")
    # The final sampled token has no forward pass, hence only output_tokens - 1
    # generated K/V entries are appended.
    expected_final_cache = cache_len_after_prefill + max(0, int(generated_ids.shape[-1]) - 1)
    if final_layer_lengths[0] != expected_final_cache:
        raise RuntimeError(
            f"SnapKV final cache length {final_layer_lengths[0]} != expected {expected_final_cache}"
        )
    text = tokenizer.decode(generated_ids, skip_special_tokens=True)
    generated_path = write_text(text_dir / f"{slug}.generated.txt", text)
    retained = cache_len_after_prefill
    record = {
        "timestamp_utc": utc_timestamp(), "run_id": run_id, "benchmark_name": "RULER",
        "subset": subset, "context_length_target": context_length_target,
        "case_name": case_name, "model_name": model_name, "model_dtype": torch_dtype,
        "attn_implementation": attn_implementation, "method": "SnapKVSimulation",
        "mechanism_fidelity": "official_observation_vote_prompt_cache_replacement",
        "official_reference_revision": "e216ddc84c5bd210378cbdbbba12ba02102aa640",
        "input_tokens": input_tokens, "output_tokens": int(generated_ids.shape[-1]),
        "max_new_tokens": max_new_tokens, "max_capacity_prompt": plan.max_capacity_prompt,
        "cache_capacity_requested": plan.token_budget_requested,
        "token_budget_requested": plan.token_budget_requested,
        "retention_ratio_requested": plan.retention_ratio_requested,
        "budget_mode": plan.budget_mode, "window_size": plan.window_size,
        "prefix_capacity": plan.prefix_capacity, "kernel_size": plan.kernel_size,
        "pooling": plan.pooling, "cache_len_after_prefill": retained,
        "cache_capacity_actual": retained, "final_cache_len": final_layer_lengths[0],
        "prompt_kv_evicted": input_tokens - retained,
        "prompt_retention_ratio_actual": round(retained / input_tokens, 6),
        "full_kv_retained": False, "full_kv_lifetime": "transient_per_layer_prefill_only",
        "compressed_cache_replaces_prompt_cache": True,
        "cache_head_granularity": "query_head_after_gqa_repeat",
        "selection_granularity": "layer_query_head_token",
        "vote_timing": "once_per_layer_during_prompt_prefill",
        "decode_revote": False, "decode_reeviction": False,
        "generated_kv_policy": "append_without_recompression",
        "logical_prompt_length": input_tokens, "physical_prompt_cache_length": retained,
        "logical_position_source": "original_prompt_length_plus_generated_forward_steps",
        "physical_cache_position_source": "compressed_cache_length",
        "prefill_attention_mode": "standard_qwen3_dense_before_layer_cache_replacement",
        "decode_attention_mode": "snapkv_compressed_query_head_cache_eager",
        "first_generated_token_from_full_prefill_logits": True,
        "prefill_logits_to_keep": 1, "kernel_speedup_claimable": False,
        "prefill_latency_sec": round(prefill_latency, 6),
        "decode_latency_sec": round(decode_latency, 6),
        "total_generate_latency_sec": round(prefill_latency + decode_latency, 6),
        "prompt_text_path": prompt_path, "generated_text_path": generated_path,
        **cuda_memory_gib(),
    }
    if extra_fields:
        record.update(extra_fields)
    return record
