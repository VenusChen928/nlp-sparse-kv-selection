"""Original-position masks for exploratory gold/context substitutions."""
import numpy as np


def positions(spans):
    return np.unique(np.concatenate([np.arange(a, b, dtype=np.int64) for a, b in spans]))


def common_mask(row):
    return positions([*row["gold_spans"], (0, row["prefix_end"]), (row["n"]-32, row["n"])])


def selection(row, arm, layer, heads, seed):
    fixed = common_mask(row)
    width = row["snap_width"]
    if not len(fixed) <= width <= 1920:
        raise ValueError("fixed mask exceeds the measured head budget")
    if arm == "snap_g_only":
        return np.broadcast_to(fixed, (heads, len(fixed))).copy()
    if arm != "snap_g_random":
        raise ValueError(arm)
    context = np.arange(row["prefix_end"], row["context_end"], dtype=np.int64)
    candidates = np.setdiff1d(context, fixed, assume_unique=True)
    count = width - len(fixed)
    result = np.empty((heads, width), dtype=np.int64)
    result[:, :len(fixed)] = fixed
    for h in range(heads):
        rng = np.random.default_rng([seed, row["task_code"], row["pos"], layer, h])
        result[h, len(fixed):] = rng.choice(candidates, size=count, replace=False)
    return result


def summarize_prefix(ids, end):
    hits = (ids < end).sum(axis=-1)
    return int(hits.sum()), int((hits == end).sum()), int((ids == 0).any(axis=-1).sum())


def whole_from_value(ids, lo, hi, cut):
    """Reapply just the published second stage, preserving each head's top-k order."""
    result = ids.copy()
    sentence = np.arange(lo, hi)
    for head in result.reshape(-1, result.shape[-1]):
        inside = (lo <= head) & (head < hi)
        missing = np.setdiff1d(sentence, head[inside], assume_unique=True)
        slots = np.flatnonzero((head < cut) & ~inside)[::-1][:len(missing)]
        head[slots] = missing
    return result
