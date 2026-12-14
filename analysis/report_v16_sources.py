"""Summarize retained 128K replay outcomes and inventory the original baseline logs."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

from matched_development import paired
from primary_tests import sign_permutation
from report_inputs import CONF, DEV, Inputs, csvread, dumpcsv, name

SEED = 42
DRAWS = 10_000


def dumpjson(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def version(root):
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()


def comparisons(inputs):
    summaries, items = [], []
    for task, arm, reference in (("qa_1", "snap_g_random", "all_visible"),
                                 ("qa_1", "snap_g_only", "all_visible"),
                                 ("niah_multivalue", "quest_frozen", "snap_correct")):
        left, right = (inputs.items(task, a) for a in (arm, reference))
        # paired() checks the item ID, input hash and rendered prompt hash before computing scores.
        binary = task == "qa_1"
        stats = paired(left, right, binary)
        details = []
        for pos in sorted(left):
            a, b = left[pos], right[pos]
            details.append(dict(task=task, left=arm, right=reference, subset_position=pos,
                                source_index=a["source_index"], input_sha256=a["input_sha256"],
                                prompt_sha256=a["prompt_sha256"], left_run=a["rid"], right_run=b["rid"],
                                left_score=a["official_score"], right_score=b["official_score"],
                                difference=a["official_score"]-b["official_score"]))
        items.extend(details)
        exact = stats.pop("mcnemar_exact_p")
        p = exact if binary else sign_permutation(np.array([r["difference"] for r in details]))
        summaries.append(dict(task=task, left=arm, right=reference, **stats,
                              test="two-sided exact McNemar" if binary else "two-sided paired sign-flip",
                              raw_p=p))
    return summaries, items


def confirmation_widths(inputs):
    task = "niah_multikey_3"
    out = []
    for arm in ("quest8", "quest16"):
        seen, widths, deficits = set(), [], []
        run_ids = name(task, arm, CONF)
        for rid in run_ids:
            cfg = json.loads(inputs.raw(rid, "config.json").read_bytes())
            assert cfg["task"] == task and cfg["arms"] == [arm] and cfg["length"] == 131072
            with inputs.raw(rid, "items.jsonl").open() as stream:
                for item in map(json.loads, stream):
                    pos = item["pos"]
                    assert pos not in seen and cfg["input_identities"][str(pos)] == [item["index"], item["input_sha256"]]
                    seen.add(pos)
                    for step in item["steps"]:
                        if "sparse_layers" in step:
                            widths.append(step["prompt_per_layer_head"])
                            deficits.append(step["underfill"])
        assert seen == set(range(150)) and widths
        out.append(dict(task=task, arm=arm, n=len(seen), sparse_steps=len(widths),
                        min_prompt=min(widths), max_prompt=max(widths), max_underfill=max(deficits),
                        input_rows="All item rows and steps with sparse_layers", run_ids="|".join(run_ids)))
    return out


def inventory(repo, legacy):
    lock = json.loads((repo/"provenance/upstream.json").read_bytes())
    summaries = csvread(repo/"results/ruler_baselines/scores_by_length.csv")
    runs = dict((r["method"], r["native_run_id"]) for r in summaries)
    exports, hashes = [], {}
    evidence_key = re.compile(r"visibility|target_span|gold_span|evidence|selection_sha256|selected_(indices|ids)|per_step_trace")
    for method, rid in runs.items():
        entry, = [r for r in lock["files"] if "/eval/"+rid+"/" in r["path"]]
        evaluation = (legacy/entry["path"]).parent
        prediction = evaluation.parents[1]/"pred"/rid
        fields, files, count = set(), {}, 0
        for path in sorted(prediction.glob("*/*/*.jsonl")):
            raw = path.read_bytes()
            source = "LEGACY_ROOT/" + str(path.relative_to(legacy))
            hashes[source] = hashlib.sha256(raw).hexdigest()
            lines = raw.splitlines()
            for line in lines:
                record = json.loads(line)
                fields.update(record)
            files[source] = len(lines)
            count += len(lines)
        manifest = evaluation/"export_manifest.json"
        hashes["LEGACY_ROOT/"+str(manifest.relative_to(legacy))] = sha(manifest)
        exported = json.loads(manifest.read_bytes())
        assert exported["run_id"] == rid and not exported["problems"]
        assert len(files) == 78 and count == exported["total_rows"] == 3900, (rid, len(files), count)
        # Inventory non-text sidecars too. The .txt files are prompts and generated text.
        others = [str(p.relative_to(prediction)) for p in prediction.rglob("*.*")
                  if p.suffix != ".jsonl" and not p.name.endswith((".prompt.txt", ".generated.txt"))]
        matches = sorted(k for k in fields if evidence_key.search(k))
        if matches or others:
            raise ValueError(f"Inspect candidate visibility logs before classifying {rid}: {matches}, {others[:10]}")
        exports.append(dict(method=method, run_id=rid, records=count, case_files=files,
                            logged_fields=sorted(fields), evidence_visibility_fields=matches,
                            other_sidecars=others, evaluation_files=sorted(p.name for p in evaluation.iterdir())))
    return exports, hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "runs", "legacy", "out"):
        parser.add_argument("--"+arg, type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    inputs = Inputs(args.runs.resolve())
    stats, items = comparisons(inputs)
    dumpcsv(out/"paired.csv", stats)
    dumpcsv(out/"paired-items.csv", items)
    pair_files = list(inputs.files)
    widths = confirmation_widths(inputs)
    dumpcsv(out/"confirmation-budget.csv", widths)
    baseline, upstream = inventory(repo, args.legacy.resolve())
    dumpjson(out/"baseline-inventory.json", baseline)

    paths = {str(p.relative_to(repo)): dict(sha256=h, code_revision=rev)
             for p,(h,rev) in inputs.files.items()}
    for rel in ("runs/registry.tsv", "provenance/upstream.json", "results/ruler_baselines/scores_by_length.csv"):
        paths[rel] = dict(sha256=sha(repo/rel))
    paths.update({p:dict(sha256=h) for p,h in upstream.items()})
    outputs = {}
    for file in ("paired.csv", "paired-items.csv", "confirmation-budget.csv", "baseline-inventory.json"):
        if file == "baseline-inventory.json":
            deps = ["provenance/upstream.json", "results/ruler_baselines/scores_by_length.csv", *upstream]
        else:
            candidates = pair_files if file.startswith("paired") else set(inputs.files)-set(pair_files)
            deps = ["runs/registry.tsv", *sorted(str(p.relative_to(repo)) for p in candidates)]
        outputs[file] = dict(sha256=sha(out/file), sources=deps, seed=SEED if file=="paired.csv" else None)
    dumpjson(out/"provenance.json", dict(commit=version(repo), seed=SEED, draws=DRAWS,
             split=DEV, length=131072, statistical_status="exploratory, outside the registered five-test family",
             intervals="Within-pair left minus right, percentile bootstrap, NumPy PCG64, seed 42 reset per comparison",
             permutation="10,000 sign flips of all 50 paired differences; absolute sum, inclusive tail, plus-one p",
             confirmation_split=CONF, legacy_root=str(args.legacy.resolve()), outputs=outputs, source_files=paths))


if __name__ == "__main__":
    main()
