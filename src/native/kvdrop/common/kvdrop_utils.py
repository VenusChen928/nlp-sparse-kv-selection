import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import torch

from RULER.pred_pipeline.inference import (
    cache_sequence_length,
    cuda_memory_gib,
    first_model_device,
    maybe_sync_cuda,
    reset_cuda_peak_memory,
    safe_slug,
    utc_timestamp,
    write_text,
)


def _slice_cache_tensor(tensor: Any, keep_indices: torch.Tensor) -> Any:
    if not hasattr(tensor, "index_select"):
        return tensor
    seq_dim = -2
    return tensor.index_select(seq_dim, keep_indices.to(tensor.device))


def prune_past_key_values(past_key_values: Any, keep_mask: Sequence[bool]) -> Any:
    keep_indices_cpu = torch.tensor(
        [index for index, keep in enumerate(keep_mask) if keep],
        dtype=torch.long,
    )
    if past_key_values is None:
        return None

    if hasattr(past_key_values, "key_cache") and hasattr(past_key_values, "value_cache"):
        for layer_idx in range(len(past_key_values.key_cache)):
            past_key_values.key_cache[layer_idx] = _slice_cache_tensor(
                past_key_values.key_cache[layer_idx],
                keep_indices_cpu,
            )
            past_key_values.value_cache[layer_idx] = _slice_cache_tensor(
                past_key_values.value_cache[layer_idx],
                keep_indices_cpu,
            )
        if hasattr(past_key_values, "_seen_tokens"):
            past_key_values._seen_tokens = int(keep_indices_cpu.numel())
        return past_key_values

    if hasattr(past_key_values, "layers"):
        for layer in past_key_values.layers:
            for key_attr, value_attr in (
                ("keys", "values"),
                ("key_cache", "value_cache"),
            ):
                if hasattr(layer, key_attr) and hasattr(layer, value_attr):
                    setattr(
                        layer,
                        key_attr,
                        _slice_cache_tensor(getattr(layer, key_attr), keep_indices_cpu),
                    )
                    setattr(
                        layer,
                        value_attr,
                        _slice_cache_tensor(getattr(layer, value_attr), keep_indices_cpu),
                    )
        if hasattr(past_key_values, "_seen_tokens"):
            past_key_values._seen_tokens = int(keep_indices_cpu.numel())
        return past_key_values

    if isinstance(past_key_values, tuple):
        if past_key_values and isinstance(past_key_values[0], torch.Tensor):
            return tuple(
                _slice_cache_tensor(tensor, keep_indices_cpu)
                for tensor in past_key_values
            )
        return tuple(prune_past_key_values(layer, keep_mask) for layer in past_key_values)
    if isinstance(past_key_values, list):
        if past_key_values and isinstance(past_key_values[0], torch.Tensor):
            return [_slice_cache_tensor(tensor, keep_indices_cpu) for tensor in past_key_values]
        return [prune_past_key_values(layer, keep_mask) for layer in past_key_values]
    return past_key_values


def _model_forward_with_optional_cache_position(
    model: torch.nn.Module,
    *,
    input_ids: torch.Tensor,
    attention_mask: torch.Tensor,
    past_key_values: Any,
    position_index: int,
) -> Any:
    position_ids = torch.tensor(
        [[position_index]],
        dtype=torch.long,
        device=input_ids.device,
    )
    kwargs: Dict[str, Any] = {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "past_key_values": past_key_values,
        "position_ids": position_ids,
        "use_cache": True,
    }
    cache_position = torch.tensor(
        [position_index],
        dtype=torch.long,
        device=input_ids.device,
    )
    try:
        return model(**kwargs, cache_position=cache_position)
    except TypeError:
        return model(**kwargs)


def greedy_decode_from_pruned_cache(
    *,
    model: torch.nn.Module,
    prefill_logits: torch.Tensor,
    past_key_values: Any,
    original_input_tokens: int,
    max_new_tokens: int,
    eos_token_id: Optional[int],
) -> Tuple[torch.Tensor, Any]:
    if max_new_tokens <= 0:
        return torch.empty(
            (0,),
            dtype=torch.long,
            device=prefill_logits.device,
        ), past_key_values

    generated_ids: List[torch.Tensor] = []
    next_token = torch.argmax(prefill_logits[:, -1, :], dim=-1, keepdim=True)
    device = next_token.device

    for step in range(max_new_tokens):
        generated_ids.append(next_token[0].detach())
        token_id = int(next_token.item())
        if eos_token_id is not None and token_id == int(eos_token_id):
            break
        if step == max_new_tokens - 1:
            break

        current_cache_len = cache_sequence_length(past_key_values)
        if current_cache_len is None:
            current_cache_len = original_input_tokens + step
        attention_mask = torch.ones(
            (1, current_cache_len + 1),
            dtype=torch.long,
            device=device,
        )
        outputs = _model_forward_with_optional_cache_position(
            model,
            input_ids=next_token,
            attention_mask=attention_mask,
            past_key_values=past_key_values,
            position_index=original_input_tokens + step,
        )
        past_key_values = getattr(outputs, "past_key_values", past_key_values)
        next_token = torch.argmax(outputs.logits[:, -1, :], dim=-1, keepdim=True)

    return torch.cat(generated_ids, dim=0), past_key_values


def run_kv_drop_generation_case(
    *,
    model: torch.nn.Module,
    tokenizer: Any,
    encoded: Dict[str, torch.Tensor],
    prompt_text: str,
    kv_keep_mask: Sequence[bool],
    output_dir: Path,
    run_id: str,
    case_name: str,
    model_name: str,
    torch_dtype: str,
    attn_implementation: str,
    max_new_tokens: int,
    benchmark_name: str,
    subset: str,
    context_length_target: Optional[int],
    method: str,
    compression_ratio: Any,
    active_budget: Any,
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    input_tokens = int(encoded["input_ids"].shape[-1])
    if len(kv_keep_mask) != input_tokens:
        raise ValueError(
            f"kv_keep_mask length {len(kv_keep_mask)} does not match "
            f"input token length {input_tokens}"
        )

    device = first_model_device(model)
    encoded = {key: value.to(device) for key, value in encoded.items()}

    case_slug = safe_slug(case_name)
    text_dir = output_dir / "texts" / run_id
    prompt_path = write_text(text_dir / f"{case_slug}.prompt.txt", prompt_text)

    with torch.inference_mode():
        reset_cuda_peak_memory()
        maybe_sync_cuda()
        prefill_start = time.perf_counter()
        prefill_outputs = model(**encoded, use_cache=True)
        maybe_sync_cuda()
        prefill_latency = time.perf_counter() - prefill_start

        past_key_values = getattr(prefill_outputs, "past_key_values", None)
        prefill_cache_len = cache_sequence_length(past_key_values)
        if prefill_cache_len is not None and prefill_cache_len != input_tokens:
            raise ValueError(
                f"prefill cache length {prefill_cache_len} does not match "
                f"input token length {input_tokens}"
            )
        prefill_logits = prefill_outputs.logits
        pruned_past_key_values = prune_past_key_values(past_key_values, kv_keep_mask)
        pruned_cache_len = cache_sequence_length(pruned_past_key_values)

        maybe_sync_cuda()
        decode_start = time.perf_counter()
        output_ids, final_past_key_values = greedy_decode_from_pruned_cache(
            model=model,
            prefill_logits=prefill_logits,
            past_key_values=pruned_past_key_values,
            original_input_tokens=input_tokens,
            max_new_tokens=max_new_tokens,
            eos_token_id=tokenizer.eos_token_id,
        )
        maybe_sync_cuda()
        decode_latency = time.perf_counter() - decode_start
        final_cache_len = cache_sequence_length(final_past_key_values)

        del prefill_outputs, prefill_logits, past_key_values, pruned_past_key_values
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    output_tokens = int(output_ids.shape[-1])
    generated_text = tokenizer.decode(output_ids, skip_special_tokens=True)
    generated_text_path = write_text(text_dir / f"{case_slug}.generated.txt", generated_text)

    memory = cuda_memory_gib()
    total_generate_latency = prefill_latency + decode_latency
    avg_decode_latency = decode_latency / output_tokens if output_tokens > 0 else None

    record: Dict[str, Any] = {
        "timestamp_utc": utc_timestamp(),
        "run_id": run_id,
        "benchmark_name": benchmark_name,
        "subset": subset,
        "case_name": case_name,
        "model_name": model_name,
        "model_dtype": torch_dtype,
        "attn_implementation": attn_implementation,
        "method": method,
        "compression_ratio": compression_ratio,
        "active_budget": active_budget,
        "use_cache": True,
        "context_length_target": context_length_target,
        "input_tokens": input_tokens,
        "max_new_tokens": max_new_tokens,
        "output_tokens": output_tokens,
        "total_cache_len": prefill_cache_len if prefill_cache_len is not None else input_tokens,
        "active_visible_len": (
            pruned_cache_len if pruned_cache_len is not None else int(sum(kv_keep_mask))
        ),
        "final_cache_len": final_cache_len,
        "prefill_latency_sec": round(prefill_latency, 6),
        "decode_latency_sec": round(decode_latency, 6),
        "total_generate_latency_sec": round(total_generate_latency, 6),
        "avg_decode_latency_per_token_sec_est": (
            round(avg_decode_latency, 6) if avg_decode_latency is not None else None
        ),
        "first_generated_token_from_full_prefill_logits": True,
        "prompt_text_path": prompt_path,
        "generated_text_path": generated_text_path,
        **memory,
    }
    if extra_fields:
        record.update(extra_fields)
    return record

