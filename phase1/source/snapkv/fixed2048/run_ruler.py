#!/usr/bin/env python3
"""SnapKV fixed-2048 variant entry point."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from snapkv.common.runner import run


if __name__ == "__main__":
    run(
        default_output_dir="snapkv/fixed2048/ruler_results/pred",
        variant_name="fixed2048",
        required_token_budget=2048,
        required_window_size=32,
        required_kernel_size=5,
        required_pooling="avgpool",
    )
