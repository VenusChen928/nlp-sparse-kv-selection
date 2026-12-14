"""Report an unscored E0 smoke using the verified raw outputs of that run."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

PAIRS = {
    "all_visible": "dense_reference",
    "snap_physical": "snap_correct",
    "quest_mask": "quest8",
}


def compare(pos, source_index, arm, reference_arm, item, reference):
    deltas = item["deltas"]
    pairs = zip(item["tokens"], reference["tokens"])
    first_difference = next((step for step, (a, b) in enumerate(pairs) if a != b), None)
    common_steps = min(len(item["tokens"]), len(reference["tokens"]))
    if first_difference is not None:
        common_steps = first_difference + 1  # Input prefixes still match at this step.
    assert common_steps > 0 and [d["step"] for d in deltas] == list(range(common_steps))
    positions_equal = None
    if arm in ("snap_physical", "quest_mask", "quest_gather"):
        compared_steps = [0] if arm == "snap_physical" else range(common_steps)
        positions_equal = all(
            item["steps"][s]["selection_sha256"] == reference["steps"][s]["selection_sha256"]
            for s in compared_steps
        )
    return dict(
        pos=pos, source_index=source_index, backend=arm, reference=reference_arm,
        first_ids=[item["tokens"][0], reference["tokens"][0]],
        answer_equal=item["pred"] == reference["pred"],
        token_sequence_equal=item["tokens"] == reference["tokens"],
        first_different_token_step=first_difference, position_ids_equal=positions_equal,
        common_prefix_steps=deltas,
    )


def needle_pair(pos, label, task, before, after):
    gold = {s["expected"] for s in label["spans"] if s["role"] == "target"}
    check = {}
    if task == "niah_multikey_2":
        for name, record in (("present", before), ("removed", after)):
            line = next((s.strip() for s in record["pred"].splitlines() if s.strip()), "")
            # Also preserve a short standalone number, e.g. a truncated needle answer.
            match = (re.search(r"(?<![\w,])(\d{1,3}(?:,\d{3})+|\d{7})(?![\w,])", line)
                     or re.fullmatch(r"\W*(\d+)\W*", line))
            value = match.group(1).replace(",", "") if match else None
            check[name + "_leading_value"] = value
            check[name + "_matches_gold"] = value in gold if value is not None else None
    return dict(
        pos=pos, source_index=label["index"], gold=sorted(gold), **check,
        answers=[before["pred"], after["pred"]],
        first_ids=[before["tokens"][0], after["tokens"][0]],
        full_visibility=[r["steps"][0]["visibility"]["full"] for r in (before, after)],
    )


def summarize(root, registry, output, step_table=None):
    raw = (root / "config.json").read_bytes()
    cfg = json.loads(raw)
    with registry.open() as f:
        run, = [r for r in csv.DictReader(f, delimiter="\t") if r["run_id"] == cfg["run_id"]]
    assert run["status"] == "smoke_completed_unscored"
    assert hashlib.sha256(raw).hexdigest() == run["config_sha256"]
    assert run["experiment"] == cfg["experiment"] == "E0 smoke" and cfg["score"] == "disabled"
    assert run["code_revision"] == cfg["code_revision"] and run["manifest_sha256"] == cfg["manifest_sha256"]
    assert run["split"] == cfg["split"] and Path(run["output_path"]).resolve() == root.resolve()
    for line in (root / "retained.sha256").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        with (root / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == digest, name

    with gzip.open(root / "decoded_labels.jsonl.gz", "rt") as f:
        labels = {label["pos"]: label for label in map(json.loads, f)}
    assert set(labels) == set(cfg["label_positions"])
    with (root / "items.jsonl").open() as f:
        records = list(map(json.loads, f))
    items = {(r["pos"], r["arm"]): r for r in records}
    assert len(records) == len(items) == len(cfg["item_positions"]) * len(cfg["arms"])
    comparisons, ablations, costs, budgets = [], [], [], []
    for pos in cfg["item_positions"]:
        label = labels[pos]
        prompt_length = label["actual_prompt_tokens"]
        for arm in cfg["arms"]:
            r = items[pos, arm]
            assert r["task"] == cfg["task"] and r["index"] == label["index"]
            assert r["input_sha256"] == label["input_sha256"] and r["prompt_sha256"] == label["generation_prompt_sha256"]
            assert 0 < len(r["tokens"]) == len(r["steps"]) <= cfg["cap"]
            for step, s in enumerate(r["steps"]):
                if "sparse_layers" not in s:
                    assert s["dense_count"] == prompt_length + step
                    continue
                width = s["prompt_per_layer_head"]
                assert width <= cfg["prompt_limit"] and s["underfill"] == cfg["prompt_limit"] - width
                assert s["generated_per_layer_head"] == step
                assert s["total_per_layer_head"] == width + step <= cfg["budget"]
                if arm.startswith("quest"):
                    # Both page sizes budget complete 16-position groups plus the common valid tail.
                    assert width == cfg["prompt_limit"] - (-prompt_length % 16)
                    assert s["dense_per_layer_head"] == prompt_length + step
                else:
                    assert width == cfg["snap_voted"] + cfg["snap_protected"]
                    assert s["dense_per_layer_head"] == 0
            first = r["steps"][0]
            budgets.append(dict(pos=pos, arm=arm, sparse_layers=first.get("sparse_layers", 0),
                                prompt=first.get("prompt_per_layer_head"), underfill=first.get("underfill"),
                                final=r["steps"][-1].get("total_per_layer_head"),
                                dense_layers=len(cfg["quest_dense_layers"]) if arm.startswith("quest") else first.get("dense_layers", 0)))
            costs.append(dict(task=cfg["task"], pos=pos, arm=arm, seconds=r["seconds"],
                              allocated_gib=r["allocated_gib"], reserved_gib=r["reserved_gib"],
                              steps=len(r["tokens"]), cap_hit=r["cap_hit"]))
        for arm, reference in PAIRS.items():
            comparisons.append(compare(pos, label["index"], arm, reference,
                                       items[pos, arm], items[pos, reference]))
        if (pos, "needle_present") in items:
            ablations.append(needle_pair(pos, label, cfg["task"], items[pos, "needle_present"],
                                         items[pos, "needle_removed"]))
    output.write_text(json.dumps(dict(run=run, task=cfg["task"], comparisons=comparisons,
                                      ablations=ablations, costs=costs, budgets=budgets), indent=2) + "\n")
    if step_table:
        with step_table.open("w", newline="") as f:
            columns = ["run_id", "task", "subset_position", "source_index", "backend", "reference",
                       "step", "max", "mean", "ref_margin", "same_argmax"]
            writer = csv.DictWriter(f, columns, lineterminator="\n")
            writer.writeheader()
            for pair in comparisons:
                for step in pair["common_prefix_steps"]:
                    writer.writerow(dict(run_id=run["run_id"], task=cfg["task"],
                                         subset_position=pair["pos"], source_index=pair["source_index"],
                                         backend=pair["backend"], reference=pair["reference"], **step))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("run", "registry", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--step-table", type=Path)
    args = parser.parse_args()
    summarize(args.run, args.registry, args.output, args.step_table)
