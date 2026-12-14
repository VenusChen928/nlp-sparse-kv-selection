"""Full-span statistics for original prompt positions, excluding dense layers."""
import numpy as np


def span_visibility(positions, spans):
    """positions [layers, heads, slots], spans [targets, 2], half-open.

    Count coverage in a sorted set via two binary searches per span.
    Union coverage is a reference. Each layer and head gets one vote.
    """
    positions = np.sort(np.asarray(positions), axis=-1)
    spans = np.asarray(spans, dtype=np.int64)
    if positions.ndim != 3 or spans.ndim != 2 or spans.shape[1] != 2:
        raise ValueError("invalid position or span dimensions")
    if np.any(np.diff(positions, axis=-1) == 0) or np.any(spans[:,1] <= spans[:,0]):
        raise ValueError("duplicate position or empty target")
    def coverage(row):
        edges = np.searchsorted(row, spans)
        return (edges[:,1] - edges[:,0]) / (spans[:,1] - spans[:,0])
    fractions = np.stack([coverage(row) for row in positions.reshape(-1, positions.shape[-1])])
    per_layer = (fractions == 1).reshape(*positions.shape[:2], -1).mean(axis=(1,2))
    union = coverage(np.unique(positions))
    return dict(full=float((fractions == 1).mean()), mean_token=float(fractions.mean()),
                per_layer=per_layer.tolist(), union_full=float((union == 1).mean()),
                union_mean=float(union.mean()), per_span_full=(fractions == 1).mean(0).tolist())
