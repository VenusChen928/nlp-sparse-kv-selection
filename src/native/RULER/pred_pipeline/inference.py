import json
import os
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


DEFAULT_MODEL_NAME = "Qwen/Qwen3-4B-Instruct-2507"


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_context_lengths(value: str) -> List[int]:
    lengths = []
    for item in parse_csv(value):
        try:
            lengths.append(int(item))
        except ValueError as exc:
            raise ValueError(f"Invalid context length: {item!r}") from exc
    return lengths


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_run_id(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}_{stamp}"


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def torch_dtype_from_name(name: str) -> Any:
    normalized = name.lower()
    if normalized == "auto":
        return "auto"
    mapping = {
        "bf16": torch.bfloat16,
        "bfloat16": torch.bfloat16,
        "fp16": torch.float16,
        "float16": torch.float16,
        "fp32": torch.float32,
        "float32": torch.float32,
    }
    if normalized not in mapping:
        raise ValueError(f"Unsupported torch dtype: {name}")
    return mapping[normalized]


def first_model_device(model: torch.nn.Module) -> torch.device:
    return next(model.parameters()).device


def maybe_sync_cuda() -> None:
    if torch.cuda.is_available():
        torch.cuda.synchronize()


def reset_cuda_peak_memory() -> None:
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def cuda_memory_gib() -> Dict[str, Optional[float]]:
    if not torch.cuda.is_available():
        return {
            "peak_gpu_memory_allocated_gib": None,
            "peak_gpu_memory_reserved_gib": None,
        }
    return {
        "peak_gpu_memory_allocated_gib": round(
            torch.cuda.max_memory_allocated() / 1024**3, 4
        ),
        "peak_gpu_memory_reserved_gib": round(
            torch.cuda.max_memory_reserved() / 1024**3, 4
        ),
    }


def safe_slug(value: str, max_len: int = 96) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_")
    return slug[:max_len] or "case"


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fout:
        fout.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_text(path: Path, content: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return str(path)


def render_chat_prompt(tokenizer: Any, user_prompt: str) -> str:
    messages = [{"role": "user", "content": user_prompt}]
    if hasattr(tokenizer, "apply_chat_template"):
        try:
            return tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            pass
        try:
            return tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
        except Exception:
            pass
    return user_prompt


RULER_PROMPT_MODES = (
    "chat",
    "chat_with_answer_prefix",
    "official_raw",
    "official_raw_with_answer_prefix",
)


def build_ruler_prompt(
    tokenizer: Any,
    row: Dict[str, Any],
    prompt_mode: str,
) -> Tuple[str, Dict[str, Any]]:
    """Build the actual prompt sent to the model for a stored RULER row."""
    if prompt_mode not in RULER_PROMPT_MODES:
        raise ValueError(
            f"Unsupported prompt_mode={prompt_mode!r}; "
            f"expected one of {', '.join(RULER_PROMPT_MODES)}"
        )

    input_text = str(row["input"])
    answer_prefix = str(row.get("answer_prefix") or "")
    uses_chat_template = prompt_mode.startswith("chat")
    uses_answer_prefix = prompt_mode.endswith("with_answer_prefix")

    if uses_chat_template:
        prompt_text = render_chat_prompt(tokenizer, input_text)
    else:
        prompt_text = input_text
    if uses_answer_prefix:
        prompt_text += answer_prefix

    return prompt_text, {
        "prompt_mode": prompt_mode,
        "uses_chat_template": uses_chat_template,
        "uses_answer_prefix": uses_answer_prefix,
        "answer_prefix": answer_prefix,
        "answer_prefix_chars": len(answer_prefix),
    }


def token_count(tokenizer: Any, prompt_text: str) -> int:
    encoded = tokenizer(prompt_text, return_tensors="pt", add_special_tokens=False)
    return int(encoded["input_ids"].shape[-1])


def synthetic_user_prompt(tokenizer: Any, target_tokens: int) -> Tuple[str, int]:
    marker = "STATE_CONDITIONED_FULLKV_2026"
    filler = (
        "The grass is green. The sky is blue. The sun is yellow. "
        "This filler sentence exists only to grow the prompt while preserving "
        "one hidden marker for a FullKV sanity check. "
    )

    def build(n_blocks: int) -> str:
        body = filler * n_blocks
        return (
            "A secret marker is hidden in the following long context. "
            "Remember it exactly.\n\n"
            f"{body}\n\nSecret marker: {marker}.\n\n"
            "Question: What is the secret marker? Answer with only the marker."
        )

    def rendered_len(n_blocks: int) -> int:
        return token_count(tokenizer, render_chat_prompt(tokenizer, build(n_blocks)))

    low, high = 1, max(2, target_tokens // 20)
    while rendered_len(high) < target_tokens:
        low = high
        high *= 2

    best = low
    while low <= high:
        mid = (low + high) // 2
        current = rendered_len(mid)
        if current <= target_tokens:
            best = mid
            low = mid + 1
        else:
            high = mid - 1

    user_prompt = build(best)
    rendered = render_chat_prompt(tokenizer, user_prompt)
    return user_prompt, token_count(tokenizer, rendered)


def config_summary(model: torch.nn.Module, model_name: str, torch_dtype: str) -> Dict[str, Any]:
    config = model.config
    hidden_size = getattr(config, "hidden_size", None)
    num_attention_heads = getattr(config, "num_attention_heads", None)
    head_dim = getattr(config, "head_dim", None)
    if head_dim is None and hidden_size and num_attention_heads:
        head_dim = hidden_size // num_attention_heads

    return {
        "model_name": model_name,
        "model_type": getattr(config, "model_type", None),
        "model_dtype": torch_dtype,
        "num_layers": getattr(config, "num_hidden_layers", None),
        "num_attention_heads": num_attention_heads,
        "num_key_value_heads": getattr(config, "num_key_value_heads", None),
        "head_dim": head_dim,
        "hidden_size": hidden_size,
        "intermediate_size": getattr(config, "intermediate_size", None),
        "max_position_embeddings": getattr(config, "max_position_embeddings", None),
        "rope_theta": getattr(config, "rope_theta", None),
        "use_sliding_window": getattr(config, "use_sliding_window", None),
        "sliding_window": getattr(config, "sliding_window", None),
    }


def load_tokenizer(model_path: str, trust_remote_code: bool = False) -> Any:
    tokenizer = AutoTokenizer.from_pretrained(
        model_path,
        padding_side="left",
        trust_remote_code=trust_remote_code,
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
        tokenizer.pad_token_id = tokenizer.eos_token_id
    return tokenizer


def load_model(
    model_path: str,
    torch_dtype: str,
    device_map: str,
    attn_implementation: str,
    trust_remote_code: bool = False,
) -> torch.nn.Module:
    kwargs: Dict[str, Any] = {
        "torch_dtype": torch_dtype_from_name(torch_dtype),
        "device_map": device_map,
        "low_cpu_mem_usage": True,
        "trust_remote_code": trust_remote_code,
    }
    if attn_implementation != "auto":
        kwargs["attn_implementation"] = attn_implementation
    model = AutoModelForCausalLM.from_pretrained(model_path, **kwargs)
    model.config.use_cache = True
    model.eval()
    return model


def cache_sequence_length(past_key_values: Any) -> Optional[int]:
    if past_key_values is None:
        return None
    if hasattr(past_key_values, "get_seq_length"):
        try:
            return int(past_key_values.get_seq_length())
        except Exception:
            return None
    if isinstance(past_key_values, (tuple, list)) and past_key_values:
        first_layer = past_key_values[0]
        if isinstance(first_layer, (tuple, list)) and first_layer:
            key_tensor = first_layer[0]
            if hasattr(key_tensor, "shape") and len(key_tensor.shape) >= 3:
                return int(key_tensor.shape[-2])
    return None


def run_encoded_generation_case(
    *,
    model: torch.nn.Module,
    tokenizer: Any,
    encoded: Dict[str, torch.Tensor],
    prompt_text: str,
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
    device = first_model_device(model)
    encoded = {key: value.to(device) for key, value in encoded.items()}

    case_slug = safe_slug(case_name)
    text_dir = output_dir / "texts" / run_id
    prompt_path = write_text(text_dir / f"{case_slug}.prompt.txt", prompt_text)

    prefill_latency = None
    total_cache_len = None
    with torch.inference_mode():
        reset_cuda_peak_memory()
        maybe_sync_cuda()
        prefill_start = time.perf_counter()
        prefill_outputs = model(**encoded, use_cache=True)
        maybe_sync_cuda()
        prefill_latency = time.perf_counter() - prefill_start
        total_cache_len = cache_sequence_length(
            getattr(prefill_outputs, "past_key_values", None)
        )
        del prefill_outputs
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        reset_cuda_peak_memory()
        maybe_sync_cuda()
        generation_start = time.perf_counter()
        generated = model.generate(
            **encoded,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            use_cache=True,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
        maybe_sync_cuda()
        total_generate_latency = time.perf_counter() - generation_start

    output_ids = generated[0, input_tokens:]
    output_tokens = int(output_ids.shape[-1])
    generated_text = tokenizer.decode(output_ids, skip_special_tokens=True)
    generated_text_path = write_text(text_dir / f"{case_slug}.generated.txt", generated_text)

    memory = cuda_memory_gib()
    avg_decode_latency = None
    if output_tokens > 0 and prefill_latency is not None:
        avg_decode_latency = max(total_generate_latency - prefill_latency, 0.0) / output_tokens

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
        "total_cache_len": total_cache_len if total_cache_len is not None else input_tokens,
        "active_visible_len": total_cache_len if total_cache_len is not None else input_tokens,
        "prefill_latency_sec": round(prefill_latency, 6),
        "total_generate_latency_sec": round(total_generate_latency, 6),
        "avg_decode_latency_per_token_sec_est": (
            round(avg_decode_latency, 6) if avg_decode_latency is not None else None
        ),
        "prompt_text_path": prompt_path,
        "generated_text_path": generated_text_path,
        **memory,
    }
    if extra_fields:
        record.update(extra_fields)
    return record


def run_fullkv_case(
    *,
    model: torch.nn.Module,
    tokenizer: Any,
    prompt_text: str,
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
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    encoded = tokenizer(prompt_text, return_tensors="pt", add_special_tokens=False)
    return run_encoded_generation_case(
        model=model,
        tokenizer=tokenizer,
        encoded=encoded,
        prompt_text=prompt_text,
        output_dir=output_dir,
        run_id=run_id,
        case_name=case_name,
        model_name=model_name,
        torch_dtype=torch_dtype,
        attn_implementation=attn_implementation,
        max_new_tokens=max_new_tokens,
        benchmark_name=benchmark_name,
        subset=subset,
        context_length_target=context_length_target,
        method="FullKV",
        compression_ratio=0,
        active_budget="full",
        extra_fields=extra_fields,
    )
