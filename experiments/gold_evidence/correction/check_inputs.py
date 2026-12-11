"""CPU-check all unique repaired inputs and the spans that X4 could add back."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np
from transformers import AutoTokenizer
from campaign import GEOMETRY, HISTORICAL, MK, PARENTS, ROOT

sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native")]
from kv_selection.evidence import prepare_item
from kv_selection.posthoc_masks import positions


def check(runs, output):
    geometry = json.loads(GEOMETRY.read_bytes())
    with HISTORICAL.open() as f:
        old = {(r["task"], int(r["subset_position"])):r for r in csv.DictReader(f)}
    with (HISTORICAL.parent / "historical-confirmation-items.csv").open() as f:
        conf = {int(r["subset_position"]):r for r in csv.DictReader(f)}
    tok = None
    summary = []
    for index in (0, 9, 2):
        cfg = json.loads((runs / PARENTS[index] / "config.json").read_bytes())
        fresh = index == 2
        if tok is None:
            tok = AutoTokenizer.from_pretrained(cfg["tokenizer_root"], local_files_only=True)
        task = cfg["task"]
        counts, overlaps, prefix = [], [], []
        with (Path(cfg["data_root"]) / task / "131072.jsonl").open() as f:
            for p, row in enumerate(map(json.loads, f)):
                item = prepare_item(row, tok, Path(cfg["qa_root"]), False, measure_prefix=True)
                g = conf[p] if fresh else geometry[task][p]
                assert not item.audit["flags"] and row["index"] == item.row["index"]
                assert (item.audit["input_sha256"], item.audit["generation_prompt_sha256"]) == (
                    g["input_sha256"], g["prompt_sha256"])
                end = item.audit["prefix_end"]
                prefix.append(end)
                target = positions([(s["start"],s["end"]) for s in item.spans if s["role"] == "target"])
                assert max(target) < item.cut and target.size <= cfg["snap_voted"]
                counts.append(len(target))
                if not fresh:
                    assert (item.cut, end) == (g["cut"], g["prefix_end"])
                    unit = positions(g["gold_spans"])
                    assert np.isin(target, unit).all()
                    if task == "qa_1":
                        assert np.array_equal(unit, target)
                    # X4 can only add back missing prefix IDs or, in the nested arm,
                    # missing sentence IDs. Count distractor IDs in that entire union.
                    dist = np.zeros(len(item.ids), dtype=bool)
                    for span in item.spans:
                        if span["role"].startswith("distractor"):
                            dist[span["start"]:span["end"]] = True
                    dist[target] = False
                    overlaps.append(int(dist[np.union1d(unit, np.arange(end))].sum()))
                    assert int(old[task,p]["gold_unit_tokens"]) == len(target)
        assert len(counts) == (150 if fresh else 50)
        result = dict(task=task, split=cfg["split"], n=len(counts), original_prompt_hashes_matched=len(counts),
                      prefix_lengths=sorted(set(prefix)), target_tokens_min=min(counts), target_tokens_max=max(counts))
        if overlaps:
            result.update(items_with_distractor_overlap=sum(v>0 for v in overlaps),
                          max_addable_distractor_ids=max(overlaps),
                          upper_bound_on_reintroduced_distractor_slots=1152*sum(overlaps))
        print(result, flush=True)
        summary.append(result)
    output.write_text(json.dumps(summary, indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    check(a.runs, a.output)
