#!/usr/bin/env python3
"""StreamingLLM PostPrefill fixed-2048 variant entry point."""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from streamingLLM.common.runner import run


def locked_argv() -> list[str]:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--output-dir", default="streamingLLM/postprefill/fixed2048/ruler_results/pred")
    parser.add_argument("--cache-capacity", type=int, default=2048)
    parser.add_argument("--start-size", type=int, default=4)
    parser.add_argument("--compression-ratio", type=float)
    locked, remaining = parser.parse_known_args()
    if locked.cache_capacity != 2048:
        raise ValueError("fixed2048 requires --cache-capacity=2048")
    if locked.start_size != 4:
        raise ValueError("fixed2048 requires --start-size=4")
    if locked.compression_ratio is not None:
        raise ValueError("fixed2048 does not accept --compression-ratio")
    return [
        "--output-dir", locked.output_dir,
        "--cache-capacity", "2048",
        "--start-size", "4",
        *remaining,
    ]


if __name__ == "__main__":
    run("postprefill", locked_argv(), workspace_variant="postprefill_fixed2048")
