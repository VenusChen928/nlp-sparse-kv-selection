from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, Optional

import torch
from transformers import DynamicCache

from RULER.pred_pipeline.inference import (
    cuda_memory_gib,
    first_model_device,
    maybe_sync_cuda,
    reset_cuda_peak_memory,
    safe_slug,
    utc_timestamp,
    write_text,
)
from streamingLLM.common.cache_policy import (
    StreamingCachePlan,
    cache_length,
    compact_start_recent_cache,
    compact_rotated_cache_to_unrotated,
)
from streamingLLM.common.qwen3_pos_shift import (
    disable_qwen3_pos_shift_attention,
    enable_qwen3_pos_shift_attention,
)


def _forward_one_or_chunk(
    model: torch.nn.Module,
    input_ids: torch.Tensor,
    cache: Any,
) -> Any:
    past_len = cache_length(cache)
    q_len = int(input_ids.shape[-1])
    device = input_ids.device
    position_ids = torch.arange(past_len, past_len + q_len, device=device)[None, :]
    cache_position = torch.arange(past_len, past_len + q_len, device=device)
    attention_mask = torch.ones((1, past_len + q_len), dtype=torch.long, device=device)
    kwargs = {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "past_key_values": cache,
        "position_ids": position_ids,
        "cache_position": cache_position,
        "use_cache": True,
    }
    try:
        return model(**kwargs)
    except TypeError as exc:
        if "cache_position" not in str(exc):
            raise
        kwargs.pop("cache_position")
        return model(**kwargs)


def _decode_bounded(
    *,
    model: torch.nn.Module,
    initial_logits: torch.Tensor,
    cache: Any,
    plan: StreamingCachePlan,
    max_new_tokens: int,
    eos_token_id: Optional[int],
    rope_theta: float,
    rerotate: bool,
) -> tuple[torch.Tensor, Any, int]:
    if max_new_tokens <= 0:
        return torch.empty((0,), dtype=torch.long, device=initial_logits.device), cache, 0
    generated = []
    next_token = torch.argmax(initial_logits[:, -1, :], dim=-1, keepdim=True)
    evictions = 0
    for step in range(max_new_tokens):
        generated.append(next_token[0].detach())
        if eos_token_id is not None and int(next_token.item()) == int(eos_token_id):
            break
        if step == max_new_tokens - 1:
            break
        cache, event = compact_start_recent_cache(
            cache,
            capacity=plan.capacity - 1,
            start_size=plan.start_size,
            rope_theta=rope_theta,
            rerotate=False,
        )
        evictions += int(event["evicted_tokens"])
        outputs = _forward_one_or_chunk(model, next_token, cache)
        cache = getattr(outputs, "past_key_values", cache)
        if cache_length(cache) > plan.capacity:
            raise RuntimeError("bounded decode cache exceeded configured capacity")
        next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)
    return torch.cat(generated, dim=0), cache, evictions


def run_streaming_case(
    *,
    variant: str,
    model: torch.nn.Module,
    tokenizer: Any,
    encoded: Dict[str, torch.Tensor],
    prompt_text: str,
    plan: StreamingCachePlan,
    prefill_chunk_size: int,
    rerotate: bool,
    output_dir: Path,
    run_id: str,
    case_name: str,
    model_name: str,
    torch_dtype: str,
    attn_implementation: str,
    max_new_tokens: int,
    subset: str,
    context_length_target: int,
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if variant not in {"online", "postprefill"}:
        raise ValueError(f"Unknown StreamingLLM variant: {variant}")
    if prefill_chunk_size <= 0:
        raise ValueError("prefill_chunk_size must be positive")
    if variant == "online" and prefill_chunk_size > plan.recent_size:
        raise ValueError(
            f"prefill_chunk_size={prefill_chunk_size} exceeds recent_size={plan.recent_size}"
        )

    input_ids = encoded["input_ids"]
    input_tokens = int(input_ids.shape[-1])
    device = first_model_device(model)
    input_ids = input_ids.to(device)
    case_slug = safe_slug(case_name)
    text_dir = output_dir / "texts" / run_id
    prompt_path = write_text(text_dir / f"{case_slug}.prompt.txt", prompt_text)
    rope_scaling = getattr(model.config, "rope_scaling", None)
    if rope_scaling:
        raise ValueError("StreamingLLM Qwen3 rerotation currently requires rope_scaling=None")
    rope_theta = float(getattr(model.config, "rope_theta", 10000.0))

    prefill_evictions = 0
    with torch.inference_mode():
        reset_cuda_peak_memory()
        maybe_sync_cuda()
        prefill_start = time.perf_counter()
        cache = DynamicCache()
        if variant == "online":
            logits = None
            for start in range(0, input_tokens, prefill_chunk_size):
                chunk = input_ids[:, start : start + prefill_chunk_size]
                outputs = _forward_one_or_chunk(model, chunk, cache)
                cache = getattr(outputs, "past_key_values", cache)
                logits = outputs.logits
                cache, event = compact_start_recent_cache(
                    cache,
                    capacity=plan.capacity,
                    start_size=plan.start_size,
                    rope_theta=rope_theta,
                    rerotate=False,
                )
                prefill_evictions += int(event["evicted_tokens"])
            assert logits is not None
            initial_logits = logits
        else:
            disable_qwen3_pos_shift_attention(model)
            outputs = model(
                input_ids=input_ids,
                attention_mask=torch.ones_like(input_ids),
                use_cache=True,
                logits_to_keep=1,
            )
            cache = outputs.past_key_values
            initial_logits = outputs.logits
            rotary_emb = model.model.rotary_emb
            cache, event = compact_rotated_cache_to_unrotated(
                cache,
                capacity=plan.capacity,
                start_size=plan.start_size,
                rotary_emb=rotary_emb,
            )
            prefill_evictions = int(event["evicted_tokens"])
            enable_qwen3_pos_shift_attention(model)
        maybe_sync_cuda()
        prefill_latency = time.perf_counter() - prefill_start
        cache_len_after_prefill = cache_length(cache)

        maybe_sync_cuda()
        decode_start = time.perf_counter()
        output_ids, cache, decode_evictions = _decode_bounded(
            model=model,
            initial_logits=initial_logits,
            cache=cache,
            plan=plan,
            max_new_tokens=max_new_tokens,
            eos_token_id=tokenizer.eos_token_id,
            rope_theta=rope_theta,
            rerotate=rerotate,
        )
        maybe_sync_cuda()
        decode_latency = time.perf_counter() - decode_start

    output_tokens = int(output_ids.shape[-1])
    generated_text = tokenizer.decode(output_ids, skip_special_tokens=True)
    generated_path = write_text(text_dir / f"{case_slug}.generated.txt", generated_text)
    memory = cuda_memory_gib()
    record: Dict[str, Any] = {
        "timestamp_utc": utc_timestamp(),
        "run_id": run_id,
        "benchmark_name": "RULER",
        "subset": subset,
        "context_length_target": context_length_target,
        "case_name": case_name,
        "model_name": model_name,
        "model_dtype": torch_dtype,
        "attn_implementation": attn_implementation,
        "method": "StreamingLLMOnline" if variant == "online" else "StreamingLLMPostPrefill",
        "streamingllm_variant": variant,
        "mechanism_fidelity": "online_official_mechanism" if variant == "online" else "postprefill_proxy",
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "max_new_tokens": max_new_tokens,
        "start_size": plan.start_size,
        "recent_size": plan.recent_size,
        "cache_capacity": plan.capacity,
        "cache_capacity_actual": plan.capacity,
        "active_budget": plan.capacity,
        "budget_mode": plan.budget_mode,
        "compression_ratio": round(plan.compression_ratio_actual, 6),
        "compression_ratio_actual": round(plan.compression_ratio_actual, 6),
        "compression_ratio_requested": plan.compression_ratio_requested,
        "retention_ratio_requested": plan.retention_ratio_requested,
        "cache_capacity_requested": plan.cache_capacity_requested,
        "retention_ratio_actual": round(plan.retention_ratio_actual, 6),
        "prefill_chunk_size": prefill_chunk_size if variant == "online" else None,
        "online_exact_token_stream": variant == "online" and prefill_chunk_size == 1,
        "position_mode": "unrotated_key_pos_shift" if rerotate else "absolute_keys_compact_queries",
        "position_shift": rerotate,
        "key_cache_format": "normalized_unrotated",
        "use_cache": True,
        "first_generated_token_from_full_prefill_logits": variant == "postprefill",
        "first_generated_token_from_bounded_stream_logits": variant == "online",
        "prefill_attention_mode": "bounded_pos_shift" if variant == "online" else "standard_qwen3_absolute",
        "prefill_execution": "token_stream" if variant == "online" else "one_shot",
        "prefill_logits_to_keep": None if variant == "online" else 1,
        "postprefill_key_conversion": None if variant == "online" else "absolute_rotated_to_unrotated_once",
        "cache_len_after_prefill": cache_len_after_prefill,
        "final_cache_len": cache_length(cache),
        "prefill_evicted_tokens": prefill_evictions,
        "decode_evicted_tokens": decode_evictions,
        "prefill_latency_sec": round(prefill_latency, 6),
        "decode_latency_sec": round(decode_latency, 6),
        "total_generate_latency_sec": round(prefill_latency + decode_latency, 6),
        "prompt_text_path": prompt_path,
        "generated_text_path": generated_path,
        **memory,
    }
    if extra_fields:
        record.update(extra_fields)
    return record
