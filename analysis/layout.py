"""Translate repository-relative paths at historical Git revisions."""
from functools import lru_cache
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GUIDE = "docs/LAYOUT.md"


@lru_cache(maxsize=2)
def moves(guide=None):
    if guide is None:
        guide = (ROOT / GUIDE).read_bytes()
    rows = re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", guide.decode(), re.M)
    if not rows:
        raise ValueError("Missing layout table")
    return tuple((a.rstrip("/"), b.rstrip("/")) for a, b in rows)


def translate(path, *, reverse=False, guide=None):
    pairs = [(b, a) if reverse else (a, b) for a, b in moves(guide)]
    for old, new in sorted(pairs, key=lambda pair: -len(pair[0])):
        if path == old or path.startswith(old + "/"):
            return new + path[len(old):]
    return path


def source_path(path):
    """Find the live file for an immutable source ledger entry."""
    return ROOT / path if (ROOT / path).exists() else ROOT / translate(path)
