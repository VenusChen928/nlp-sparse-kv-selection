"""Extend the certified corrected Gold mask with the shared RQ3 prefix."""
import numpy as np

from kv_selection.posthoc_masks import whole_from_value
from kv_selection.prefix_masks import restore_prefix


def masks(raw, row):
    lo, hi = row["value_span"]
    cut, prefix = row["cut"], row["prefix_end"]
    value = np.arange(lo, hi)
    start = raw.copy()
    for head in start:
        inside = (head >= lo) & (head < hi)
        missing = np.setdiff1d(value, head[inside], assume_unique=True)
        slots = np.flatnonzero((head < cut) & ~inside)[::-1]
        head[slots[:len(missing)]] = missing
    gold, = row["gold_spans"]
    if [lo, hi] != list(gold):
        start = whole_from_value(start, *gold, cut)
    final = restore_prefix(start, prefix, cut, [gold])
    return start, final


def check(raw, start, final, row):
    """Verify each eviction against the original descending vote order."""
    cut, end = row["cut"], row["prefix_end"]
    lo, hi = row["gold_spans"][0]
    assert raw.shape == start.shape == final.shape == (32, row["snap_width"])
    assert raw.shape[-1] == 1920 and cut <= row["n"] - 32
    for ids in (start, final):
        assert np.all(np.diff(np.sort(ids, axis=-1), axis=-1) > 0)
        assert np.all(ids[:, -32:] == np.arange(row["n"] - 32, row["n"]))
        assert np.all(((ids >= lo) & (ids < hi)).sum(axis=-1) == hi-lo)
    assert np.all((final < end).sum(axis=-1) == end)
    eligible = (start >= end) & (start < cut) & ((start < lo) | (start >= hi))
    assert np.array_equal(raw[eligible], start[eligible])
    missing = end - (start < end).sum(axis=-1)
    changed = start != final
    reverse_rank = np.cumsum(eligible[:, ::-1], axis=-1)[:, ::-1]
    assert np.array_equal(changed, eligible & (reverse_rank <= missing[:, None]))
    assert np.all(final[changed] < end)
