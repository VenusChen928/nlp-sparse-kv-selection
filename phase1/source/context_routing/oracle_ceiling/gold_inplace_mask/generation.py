"""Dense-prefill, prefix-tail replay, and masked decoding."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

import torch

from RULER.pred_pipeline.inference import first_model_device, maybe_sync_cuda
from context_routing.common.token_selection import TokenSelection

from .inplace_mask import InplaceGoldMask


def generate_gold_inplace_mask(
    model: torch.nn.Module,
    tokenizer: Any,
    controller: InplaceGoldMask,
    selection: TokenSelection,
    max_new_tokens: int,
) -> Tuple[str, Dict[str, Any]]:
    """Dense-prefill full context, crop/replay the prefix tail, then mask decode."""
    input_ids = torch.tensor(
        [selection.input_ids], dtype=torch.long, device=first_model_device(model)
    )
    prompt_len = int(input_ids.shape[-1])
    if prompt_len < 2:
        raise ValueError("in-place replay requires at least two prompt tokens")

    controller.disable()
    maybe_sync_cuda()
    started = time.perf_counter()
    with torch.inference_mode():
        prefill_started = time.perf_counter()
        prefill = model(
            input_ids=input_ids,
            attention_mask=torch.ones_like(input_ids),
            use_cache=True,
            logits_to_keep=1,
        )
        cache = prefill.past_key_values
        if not hasattr(cache, "crop"):
            raise TypeError("in-place first-token replay requires a crop-capable cache")
        cache.crop(prompt_len - 1)
        del prefill
        maybe_sync_cuda()
        prefill_elapsed = time.perf_counter() - prefill_started

        visible_tensor = torch.tensor(selection.visible_prompt, dtype=torch.bool)
        controller.set_visibility(
            visible_tensor,
            device=input_ids.device,
            dtype=next(model.parameters()).dtype,
        )
        current = input_ids[:, -1:]
        generated_ids: List[int] = []
        decode_started = time.perf_counter()
        for _ in range(max_new_tokens):
            output = model(input_ids=current, past_key_values=cache, use_cache=True)
            next_id = int(torch.argmax(output.logits[:, -1, :], dim=-1).item())
            generated_ids.append(next_id)
            current = torch.tensor([[next_id]], device=input_ids.device, dtype=input_ids.dtype)
            if tokenizer.eos_token_id is not None and next_id == tokenizer.eos_token_id:
                break
        maybe_sync_cuda()
        decode_elapsed = time.perf_counter() - decode_started
    controller.disable()
    elapsed = time.perf_counter() - started
    return tokenizer.decode(generated_ids, skip_special_tokens=True), {
        "effective_prompt_tokens": prompt_len,
        "visible_prompt_tokens": len(selection.selected_indices),
        "masked_prompt_tokens": int(prompt_len - len(selection.selected_indices)),
        "output_tokens": len(generated_ids),
        "prefill_latency_sec": round(prefill_elapsed, 6),
        "decode_latency_sec": round(decode_elapsed, 6),
        "latency_sec": round(elapsed, 6),
        "first_token_source": "cropped_cache_prefix_tail_replay_under_gold_mask",
        "first_token_used_dense_fullkv_logits": False,
        "full_context_prefilled": True,
        "kv_evicted": False,
    }
