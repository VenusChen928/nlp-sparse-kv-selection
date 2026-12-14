"""Check corrected mask provenance, paired E5 evictions, RQ3 comparisons and inherited X4 losses."""
import argparse
from collections import defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import tempfile

import numpy as np
from matched_development import ROOT, paired, sha, write_table
from corrected_e5_primary import roster

MK = "niah_multikey_3"
DEV = "RULER_50_development"
CONF = "RULER_fixed150_confirmation"


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def read_items(folder, registry):
    cfg = json.loads((folder / "config.json").read_bytes())
    entry = registry[cfg["run_id"]]
    assert entry["status"] == "official_scored" and entry["config_sha256"] == sha(folder / "config.json")
    hashes = dict(s.split(maxsplit=1)[::-1] for s in (folder / "retained.sha256").read_text().splitlines())
    for path in ("official/item_scores.csv", "items.jsonl"):
        assert sha(folder / path) == hashes[path]
    scores = {int(r["subset_position"]):r for r in table(folder / "official/item_scores.csv")}
    rows = {}
    with (folder / "items.jsonl").open() as f:
        for r in map(json.loads, f):
            p = r["pos"]
            assert p not in rows and int(scores[p]["source_index"]) == r["index"]
            assert [r["index"], r["input_sha256"]] == cfg["input_identities"][str(p)]
            assert r["arm"] == scores[p]["arm"] == cfg["arms"][0]
            for s in r["steps"]:
                assert s["sparse_layers"] == 36 and s["query_heads"] == 32
                assert s["prompt_per_layer_head"] == r["steps"][0]["prompt_per_layer_head"]
            rows[p] = dict(source_index=r["index"], input_sha256=r["input_sha256"], prompt_sha256=r["prompt_sha256"],
                           official_score=float(scores[p]["official_item_score"]), pred=r["pred"],
                           width=r["steps"][0]["prompt_per_layer_head"], audit=r.get("eviction_audit"),
                           selection_sha256=r["steps"][0]["selection_sha256"])
    assert set(rows) == set(scores) == set(cfg["item_positions"])
    return rows, hashes


def run(runs, output):
    if output.exists():
        raise FileExistsError(output)
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f, delimiter="\t")}
    batch = roster(runs / "e5-correction-20261211/tasks.tsv")
    assert sorted(int(i) for i, *_ in batch) == list(range(10))
    for i, task, path, cfg in batch:
        if registry[cfg["run_id"]]["status"] != "official_scored":
            raise ValueError(f"Corrected outcomes remain sealed: {cfg['run_id']}")
    groups, occurrences = defaultdict(dict), defaultdict(list)
    prefix, comparisons, widths, x4 = [], [], [], []
    for i, task, path, cfg in batch:
        arm, = cfg["arms"]
        rows, hashes = read_items(path.parent, registry)
        parent, _ = read_items(runs / cfg["parent_run_id"], registry)
        group = groups[cfg["split"], task, arm]
        assert group.keys().isdisjoint(rows)
        group.update(rows)
        for p, row in rows.items():
            audit = row["audit"]
            for k in ("source_index", "input_sha256", "prompt_sha256"):
                assert parent[p][k] == row[k]
            assert row["width"] == parent[p]["width"] == 1920
            # Nested Gold's old value stage is separately verified by the worker. Its
            # whole-sentence control digest is checked against the historical X4 join.
            if arm != "snap_gold_needle":
                assert audit["defective_sha256"] == parent[p]["selection_sha256"]
            if arm == "snap_gold_needle" or task == "qa_1":
                name = f"visibility/{p:03}-historical.npz"
                assert sha(path.parent / name) == hashes[name]
                with np.load(path.parent / name) as saved:
                    for idx, field in enumerate(saved["fields"].tolist()):
                        occurrences[task, field].append(saved["counts"][:, :, idx])
    for (split, task, arm), rows in groups.items():
        n = 50 if split == DEV else 150
        assert set(rows) == set(range(n))
        for version in ("corrected", "original", "defective"):
            # 'defective' on the nested arm refers only to the historical value stage.
            for field in ("position_zero_heads", "full_heads"):
                count = sum(r["audit"]["prefix_counts"][version][field] for r in rows.values())
                prefix.append(dict(split=split, task=task, arm=arm, selector=("historical_value_stage" if version == "defective" and arm == "snap_gold_needle" else version), metric=field,
                                   n=n, visible_heads=count, head_observations=n*1152, fraction=count/(n*1152)))
    for split in (DEV, CONF):
        gold, rand = [groups[split,MK,a] for a in ("snap_gold","snap_random")]
        for p, g in gold.items():
            r = rand[p]
            assert all(g[k] == r[k] for k in ("source_index","input_sha256","prompt_sha256"))
            assert all(g["audit"][k] == r["audit"][k] for k in ("raw_sha256", "evicted_slots_sha256", "prefix_end"))
    for task in (MK, "qa_1"):
        arms = {"Original":read_items(runs / f"dev-matched-20261209a-{task}-snap_correct", registry)[0],
                "Snap+Gold (corrected)":groups[DEV, task, "snap_gold_needle" if task == MK else "snap_gold"],
                "G+Random":read_items(runs / f"dev-posthoc-20261211-{task}-snap_g_random", registry)[0],
                "G-only":read_items(runs / f"dev-posthoc-20261211-{task}-snap_g_only", registry)[0]}
        for a,b in combinations(arms,2):
            comparisons.append(dict(split=DEV, task=task, length=131072, left=a, right=b,
                                    **paired(arms[a], arms[b], True)))
        for p,r in arms["Snap+Gold (corrected)"].items():
            assert r["audit"]["raw_sha256"] == arms["Original"][p]["selection_sha256"]
            # Each runner verified uniqueness in an array shaped [36,32,width] on every item.
            random = arms["G+Random"][p]
            assert r["width"] == random["width"] == 1920
            widths.append(dict(task=task, subset_position=p, corrected_width=r["width"], random_width=random["width"],
                               layer_heads=1152, unequal_width_heads=0))
    for (task, field), values in occurrences.items():
        array = np.stack(values)
        assert array.shape == (50,36,32)
        for unit, v in (("one layer/head/item", array), ("sum over layer/heads per item", array.sum(axis=(1,2)))):
            x4.append(dict(task=task, field=field, unit=unit, n=v.size, median=float(np.median(v)),
                           maximum=int(v.max()), total=int(v.sum())))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        dest = Path(tmp)/"diagnostics"
        dest.mkdir()
        for name, rows in (("prefix",prefix), ("rq3-paired",comparisons), ("rq3-widths",widths), ("historical-x4",x4)):
            write_table(dest / f"{name}.csv", rows)
        dest.rename(output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(a.runs.resolve(), a.output.resolve())
