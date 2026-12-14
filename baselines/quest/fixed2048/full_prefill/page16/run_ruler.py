#!/usr/bin/env python3
"""Fixed-2048 Quest entry point with the paper-default sixteen-token pages."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quest.common.runner import run


if __name__ == "__main__":
    run(
        default_output_dir="quest/fixed2048/full_prefill/page16/ruler_results/pred",
        required_page_size=16,
        variant_name="fixed2048_full_prefill_page16",
        required_prompt_decode_axis="full_prefill",
        required_question_sparse_window_tokens=0,
        required_token_budget=2048,
    )
