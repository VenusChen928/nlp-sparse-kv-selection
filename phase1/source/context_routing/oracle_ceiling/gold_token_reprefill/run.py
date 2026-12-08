#!/usr/bin/env python3
"""Run the matched gold-token reprefill oracle."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from context_routing.oracle_ceiling.common.runner import main
from context_routing.oracle_ceiling.gold_token_reprefill import GoldTokenReprefill


if __name__ == "__main__":
    main(GoldTokenReprefill())
