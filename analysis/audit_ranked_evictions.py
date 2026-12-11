"""Recover historical first-stage high-rank evictions from retained development traces."""
import argparse
import csv
import gzip
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MK = "niah_multikey_3"


@lru_cache(maxsize=1)
def published_traces():
    result = {}
    for folder in ("matched_development", "matched_confirmation", "gold_evidence/qa1-restoration", "posthoc/prefix"):
        runs = json.loads((ROOT / "results" / folder / "provenance.json").read_bytes())["runs"]
        for r in runs:
            result[r["run_id"]] = r.get("trace_sha256") or r["traces_sha256"]
    return result


def first_steps(folder, positions=range(50)):
    expected = dict(line.split(maxsplit=1)[::-1] for line in (folder / "retained.sha256").read_text().splitlines())
    path = folder / "items.jsonl"
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected[path.name] == published_traces()[folder.name]
    with path.open() as stream:
        result = {}
        for row in map(json.loads, stream):
            assert row["pos"] not in result
            result[row["pos"]] = (row["input_sha256"], row["prompt_sha256"], row["steps"][0], row.get("posthoc"))
    assert set(result) == set(positions)
    return result


def integer(value):
    rounded = round(value)
    assert abs(rounded - value) < 1e-6
    return rounded


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def audit(runs, output):
    geometry = json.loads((ROOT / "results/posthoc/x2-geometry.json").read_bytes())
    with (ROOT / "results/gold_evidence/multikey3-sentence-fit.csv").open() as stream:
        fit = list(csv.DictReader(stream))
    output.mkdir(parents=True, exist_ok=True)
    items, summaries = [], []
    for task, rows in geometry.items():
        original = first_steps(runs / f"dev-matched-20261209a-{task}-snap_correct")
        first = first_steps(runs / (f"dev-matched-20261209a-{task}-snap_gold" if task == MK
                                   else "dev-e5qa-20261210a-qa_1-snap_gold-s0"))
        x4 = first_steps(runs / f"dev-posthoc-20261211-{task}-snap_gold_prefix")
        group = []
        for row in rows:
            p = row["pos"]
            before, after, final = original[p], first[p], x4[p]
            assert before[:2] == after[:2] == final[:2] == (row["input_sha256"], row["prompt_sha256"])
            assert final[3]["snap_correct_sha256"] == before[2]["selection_sha256"]
            assert final[3]["control_sha256"] == row["snap_selection_sha256"]
            heads = before[2]["sparse_layers"] * before[2]["query_heads"]
            width = before[2]["prompt_per_layer_head"]
            assert len(row["gold_spans"]) == 1 and heads == 1152 and width == 1920
            assert after[2]["visibility"]["full"] == 1 and final[3]["gold_full"] == 1
            n = row["gold_count"] if task != MK else int(fit[p]["value_end"]) - int(fit[p]["value_start"])
            assert 2*n <= 1888-n  # The opposite rank ends cannot overlap, even in the fullest case.
            # Each missing token replaces one previously selected non-gold token.
            removed = integer(n * heads * (1 - before[2]["visibility"]["mean_token"]))
            before_dist, after_dist = (r[2]["visibility"]["distractor_fraction_of_visible_prompt"] for r in (before, after))
            # Gold adds no non-target distractor. QA distractors are non-gold documents.
            distractors = integer((before_dist - after_dist) * heads * width)
            assert 0 <= distractors <= removed
            group.append(dict(task=task, subset_position=p, layer_heads=heads, gold_unit_tokens=n,
                              original_selection_sha256=before[2]["selection_sha256"], value_or_document_gold_sha256=after[2]["selection_sha256"],
                              whole_or_document_gold_sha256=final[3]["control_sha256"], x4_selection_sha256=final[2]["selection_sha256"],
                              high_rank_evictions=removed, distractor_key_or_value=distractors if task == MK else "",
                              non_gold_document_tokens=distractors if task != MK else ""))
        items.extend(group)
        for name in ("high_rank_evictions", "distractor_key_or_value", "non_gold_document_tokens"):
            counts = [r[name] for r in group if r[name] != ""]
            if counts:
                summaries.append(dict(task=task, measure=name, unit="position occurrences summed over 1152 heads per item",
                                      n=len(counts), median=median(counts), maximum=max(counts), total=sum(counts)))
    write_csv(output / "historical-items.csv", items)
    write_csv(output / "historical-summary.csv", summaries)
    confirmed = []
    for part in range(3):
        positions = range(50*part, 50*(part+1))
        dirs = {arm:runs / f"confirm-20261210a-{MK}-snap_{arm}-s{part}" for arm in ("gold", "random")}
        old = {arm:first_steps(folder, positions) for arm, folder in dirs.items()}
        label_path = dirs["random"] / "decoded_labels.jsonl.gz"
        retained = dict(line.split(maxsplit=1)[::-1] for line in (dirs["random"] / "retained.sha256").read_text().splitlines())
        with label_path.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == retained[label_path.name]
        with gzip.open(label_path, "rt") as f:
            labels = {r["pos"]:r for r in map(json.loads, f)}
        for p in positions:
            a, b = old["gold"][p], old["random"][p]
            lab = labels[p]
            assert a[:2] == b[:2] == (lab["input_sha256"], lab["generation_prompt_sha256"])
            target, = lab["targets"]
            n = target["end"] - target["start"]
            assert a[2]["visibility"]["full"] == 1
            # Random preserves all originally visible gold and introduces no gold.
            removed = integer(n * 1152 * (1 - b[2]["visibility"]["mean_token"]))
            confirmed.append(dict(task=MK, subset_position=p, input_sha256=a[0], prompt_sha256=a[1],
                                  high_rank_evictions=removed, gold_sha256=a[2]["selection_sha256"],
                                  random_sha256=b[2]["selection_sha256"]))
    write_csv(output / "historical-confirmation-items.csv", confirmed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.runs, args.output)
