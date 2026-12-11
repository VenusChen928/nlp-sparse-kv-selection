"""Test budget-matched prefix restoration against the 50 retained whole-needle controls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from campaign import ROOT, MK3, GEOMETRY, sha
sys.path.insert(0, str(ROOT / "src"))
from kv_selection.posthoc_masks import whole_from_value
from kv_selection.prefix_masks import restore_prefix


def check(runs, output):
    folder = runs / "dev-e5needle-20261210a-niah_multikey_3-snap_gold"
    reference = json.loads((ROOT / "results/gold_evidence/multikey3-needle/summary.json").read_bytes())
    assert sha(folder / "retained.sha256") == reference["runs"][folder.name]["retained_sha256"]
    digests = {}
    for line in (folder / "retained.sha256").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        digests[name] = digest
    rows = json.loads(GEOMETRY.read_bytes())[MK3]
    swaps = []
    for row in rows:
        name = f'visibility/{row["pos"]:02}.npz'
        assert sha(folder / name) == digests[name]
        with np.load(folder / name) as item:
            original = whole_from_value(item["first_original_position_ids"], *row["gold_spans"][0], row["cut"])
        assert hashlib.sha256(original.astype("<i4").tobytes()).hexdigest() == row["snap_selection_sha256"]
        assert original.shape == (36, 32, 1920)
        cut, end = row["cut"], row["prefix_end"]
        lo, hi = row["gold_spans"][0]
        for layer in original:
            patched = restore_prefix(layer, end, cut, [(lo, hi)])
            assert layer.shape == patched.shape
            changed = layer != patched
            protected = (layer >= cut) | (layer < end) | ((layer >= lo) & (layer < hi))
            assert not np.any(changed & protected)
            assert ((patched < end).sum(axis=-1) == end).all()
            assert (np.diff(np.sort(patched, axis=-1), axis=-1) > 0).all()
            assert (np.sum((patched >= lo) & (patched < hi), axis=-1) == hi-lo).all()
            assert np.array_equal(changed.sum(axis=-1), end-(layer < end).sum(axis=-1))
            # Every eligible retained slot must outrank every evicted slot in each head.
            rank = np.arange(layer.shape[-1])
            assert (np.where(~protected & ~changed, rank, -1).max(axis=-1) <
                    np.where(changed, rank, layer.shape[-1]).min(axis=-1)).all()
            swaps.extend(changed.sum(axis=-1).tolist())
    assert len(rows) == 50 and len(swaps) == 50 * 36 * 32
    report = dict(task=MK3, split="RULER_50_development", items=len(rows), layer_heads=len(swaps),
                  control_hashes_matched=len(rows), width=1920, prefix_tokens=30,
                  prefix_swaps_min_median_max=[min(swaps), float(np.median(swaps)), max(swaps)],
                  geometry_sha256=sha(GEOMETRY), value_archive_manifest_sha256=sha(folder / "retained.sha256"))
    with output.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    check(args.runs, args.output)
