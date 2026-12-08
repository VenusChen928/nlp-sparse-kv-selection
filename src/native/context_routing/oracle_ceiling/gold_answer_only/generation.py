"""Generation for the gold-answer-only oracle."""

from __future__ import annotations

import time
from typing import Any, Dict, Tuple

import torch

from RULER.pred_pipeline.inference import first_model_device, maybe_sync_cuda

def generate_gold_answer_only(
    model: torch.nn.Module,
    tokenizer: Any,
    prompt_text: str,
    max_new_tokens: int,
) -> Tuple[str, Dict[str, Any]]:
    """Prefill only the reduced gold context, then greedily decode."""
    encoded = tokenizer(prompt_text, return_tensors="pt", add_special_tokens=False)
    input_ids = encoded["input_ids"].to(first_model_device(model))
    maybe_sync_cuda()
    started = time.perf_counter()
    with torch.inference_mode():
        generated = model.generate(
            input_ids=input_ids,
            attention_mask=torch.ones_like(input_ids),
            max_new_tokens=max_new_tokens,
            do_sample=False,
            use_cache=True,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
    maybe_sync_cuda()
    elapsed = time.perf_counter() - started
    new_ids = generated[0, input_ids.shape[-1] :].tolist()
    return tokenizer.decode(new_ids, skip_special_tokens=True), {
        "effective_prompt_tokens": int(input_ids.shape[-1]),
        "output_tokens": len(new_ids),
        "latency_sec": round(elapsed, 6),
        "first_token_source": "gold_answer_only_prompt_prefill_logits",
        "full_context_prefilled": False,
    }
