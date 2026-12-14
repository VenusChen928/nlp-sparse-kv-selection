"""Budget-matched swaps on SnapKV's original descending top-k slot order."""
import numpy as np


def restore_prefix(ids, prefix_end, cut, protected_gold=()):
    """Return the minimum prefix swap and preserve every other slot verbatim."""
    if not 0 < prefix_end <= cut:
        raise ValueError("prefix must be inside the selectable prompt")
    fixed = (ids < prefix_end) | (ids >= cut)
    for lo, hi in protected_gold:
        fixed |= (ids >= lo) & (ids < hi)
    result = ids.copy()
    prefix = np.arange(prefix_end)
    for old, new, keep in zip(ids, result, fixed, strict=True):
        missing = np.setdiff1d(prefix, old[old < prefix_end], assume_unique=True)
        slots = np.flatnonzero(~keep)[::-1][:len(missing)]
        if slots.size != missing.size:
            raise ValueError("insufficient removable SnapKV slots")
        new[slots] = missing
    return result
