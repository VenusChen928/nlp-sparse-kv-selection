"""Dense FullKV prefill followed by exact selected-token reprefill."""

from __future__ import annotations

import time
from typing import Any, Dict, Tuple

import torch

from RULER.pred_pipeline.inference import first_model_device, maybe_sync_cuda
from context_routing.common.token_selection import TokenSelection


def generate_gold_token_reprefill(
    model: torch.nn.Module,
    tokenizer: Any,
    selection: TokenSelection,
    max_new_tokens: int,
) -> Tuple[str, Dict[str, Any]]:
    """Discard dense FullKV, then generate from a compact exact-token prefill."""
    device = first_model_device(model)
    full_input_ids = torch.tensor([selection.input_ids], dtype=torch.long, device=device)

    maybe_sync_cuda()
    started = time.perf_counter()
    with torch.inference_mode():
        dense_started = time.perf_counter()
        dense_prefill = model(
            input_ids=full_input_ids,
            attention_mask=torch.ones_like(full_input_ids),
            use_cache=True,
            logits_to_keep=1,
        )
        if getattr(dense_prefill, "past_key_values", None) is None:
            raise RuntimeError("dense full-context prefill did not return a KV cache")
        del dense_prefill
        maybe_sync_cuda()
        dense_elapsed = time.perf_counter() - dense_started

        # Do not retain the dense cache while constructing the matched clean cache.
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        selected_input_ids = torch.tensor(
            [selection.selected_input_ids], dtype=torch.long, device=device
        )
        reprefill_started = time.perf_counter()
        generated = model.generate(
            input_ids=selected_input_ids,
            attention_mask=torch.ones_like(selected_input_ids),
            max_new_tokens=max_new_tokens,
            do_sample=False,
            use_cache=True,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
        maybe_sync_cuda()
        reprefill_decode_elapsed = time.perf_counter() - reprefill_started

    elapsed = time.perf_counter() - started
    new_ids = generated[0, selected_input_ids.shape[-1] :].tolist()
    return tokenizer.decode(new_ids, skip_special_tokens=True), {
        "effective_prompt_tokens": int(selected_input_ids.shape[-1]),
        "full_prefill_tokens": int(full_input_ids.shape[-1]),
        "visible_prompt_tokens": len(selection.selected_indices),
        "masked_prompt_tokens": len(selection.input_ids) - len(selection.selected_indices),
        "output_tokens": len(new_ids),
        "dense_prefill_latency_sec": round(dense_elapsed, 6),
        "reprefill_decode_latency_sec": round(reprefill_decode_elapsed, 6),
        "latency_sec": round(elapsed, 6),
        "first_token_source": "selected_token_reprefill_logits",
        "first_token_used_dense_fullkv_logits": False,
        "full_context_prefilled": True,
        "full_prefill_cache_reused": False,
        "full_prefill_cache_discarded": True,
        "full_prefill_logits_used": False,
        "selected_tokens_reprefilled": True,
        "position_policy": "compact_contiguous_from_zero",
    }
