"""Qualification checks and official per-item scoring for original development row IDs."""
import csv
import json
import math
import os
from pathlib import Path
import runpy
import subprocess
import sys

from preflight import NATIVE
from matrix import MATCHED
from summarize import compare

REFERENCES = {"all_visible": "dense_reference", "snap_physical": "snap_correct", "quest_gather": "quest8"}
OLD_RULE = "reference_margin_strictly_less_than_step_max_abs_delta"
AMENDED_RULE = "reference_margin_less_than_or_equal_to_step_max_abs_delta"


def inspect_pair(pos, arm, item, reference, tolerances):
    pair = compare(pos, item["index"], arm, REFERENCES[arm], item, reference)
    steps = pair.pop("common_prefix_steps")
    pair["max_logit_delta"] = max(s["max"] for s in steps)
    pair["peak_mean_logit_delta"] = max(s["mean"] for s in steps)
    pair["warnings"] = [s for s in steps if s["max"] > tolerances["max_logit_warning"]
                        or s["mean"] > tolerances["mean_logit_warning"]]
    reasons = []
    if any(not all(math.isfinite(s[k]) for k in ("max", "mean", "ref_margin")) for s in steps):
        reasons.append("nonfinite logit diagnostic")
    if pair["position_ids_equal"] is False:
        reasons.append("different original position IDs")
    divergence = pair["first_different_token_step"]
    pair["first_divergence"] = steps[divergence] if divergence is not None else None
    pair["numerical_tie_flip"] = False
    if divergence is not None:
        delta = steps[divergence]
        pair["diverging_token_ids"] = [item["tokens"][divergence], reference["tokens"][divergence]]
        rule = tolerances.get("allowed_first_divergence", AMENDED_RULE)
        if rule not in (OLD_RULE, AMENDED_RULE):
            raise ValueError(f"unknown first divergence rule: {rule}")
        if delta["ref_margin"] < delta["max"] or (rule == AMENDED_RULE and delta["ref_margin"] == delta["max"]):
            pair["numerical_tie_flip"] = True
        else:
            reasons.append("first divergence outside strict tie rule" if rule == OLD_RULE
                           else "first divergence outside inclusive tie rule")
    elif not (pair["token_sequence_equal"] and pair["answer_equal"]):
        reasons.append("unexplained token or decoded-answer difference")
    pair["hard_failures"] = reasons
    return pair


def check_budget(cfg, n, record):
    if not record["steps"] or len(record["steps"]) != len(record["tokens"]):
        raise ValueError("incomplete step accounting")
    for step, info in enumerate(record["steps"]):
        arm = record["arm"]
        if arm in ("dense_reference", "all_visible"):
            valid = info.get("dense_count") == n+step
        else:
            quest = arm.startswith("quest")
            expected = cfg["prompt_limit"] - ((-n % 16) if quest else 0)
            valid = (info.get("prompt_per_layer_head") == expected
                     and info.get("generated_per_layer_head") == step
                     and info.get("total_per_layer_head") == expected + step <= cfg["budget"]
                     and info.get("dense_per_layer_head") == (n+step if quest else 0)
                     and info.get("underfill") == cfg["prompt_limit"]-expected)
        if not valid:
            raise ValueError(f"budget accounting violation: {arm}, step {step}, source index {record.get('index')}")


def official_scores(cfg, source, records):
    """Preserve absolute subset positions for the deliberately non-contiguous E0 items."""
    import yaml
    assert cfg["experiment"] in ("E0 qualification",*MATCHED) and cfg["score"] == "official_per_item"
    task = cfg["task"]
    root = Path(cfg["evaluation_root"])
    root.mkdir()
    cases = {}
    with (root/f"{task}.jsonl").open("x") as f:
        for (pos, arm), r in records.items():
            row = source[pos]
            assert [r["index"], r["input_sha256"]] == cfg["input_identities"][str(pos)]
            key = f"{cfg['run_id']}/{pos}/{arm}"
            cases[key] = (pos, arm)
            f.write(json.dumps(dict(index=row["index"], input=row["input"], outputs=row["outputs"], pred=r["pred"],
                                    others=dict(id=key, task=task, source_row_position=pos,
                                                context_length=cfg["length"], source_index=row["index"], arm=arm)))+"\n")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(NATIVE/"RULER/evaluation/compat") + os.pathsep + env.get("PYTHONPATH", "")
    with (root/"evaluate_stdout.log").open("x") as log:
        subprocess.run([sys.executable, cfg["evaluator"], "--data_dir", str(root), "--benchmark", "synthetic"],
                       env=env, cwd=NATIVE, stdout=log, stderr=subprocess.STDOUT, check=True)
    metric_path = Path(cfg["metric"])
    task_spec = yaml.safe_load((metric_path.parents[2]/"synthetic.yaml").read_text())[task]["task"]
    metric = runpy.run_path(str(metric_path))["TASKS"][task_spec]["metric_fn"]
    scores, predictions, references = {}, [], []
    with (root/"submission.csv").open(newline="") as f, (root/"item_scores.csv").open("x", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(("subset_position", "source_index", "arm", "official_item_score"))
        for result in csv.DictReader(f):
            assert result["Task"] == task
            pos, arm = cases.pop(result["ID"])
            refs = source[pos]["outputs"]
            pred = result["Prediction"]
            predictions.append(pred)
            references.append(refs)
            scores[pos, arm] = metric([pred], [refs])
            writer.writerow((pos, source[pos]["index"], arm, scores[pos, arm]))
    with (root/f"summary-{task}.csv").open(newline="") as f:
        official = dict((r[0], r[1]) for r in list(csv.reader(f))[1:])
    assert not cases and official["Tasks"] == task
    assert metric(predictions, references) == float(official["Score"])
    return scores


def verdict(cfg, records, scores):
    expected = {(pos,arm) for pos in cfg["item_positions"] for arm in cfg["arms"]}
    if set(records) != expected:
        raise ValueError("incomplete qualification arm/item records")
    for record in records.values():
        check_budget(cfg, record["prompt_tokens"], record)
    if set(scores) != expected:
        raise ValueError("incomplete official scores")
    pairs = [inspect_pair(pos,arm,records[pos,arm],records[pos,ref],cfg["formal_tolerances"])
             for pos in cfg["item_positions"] for arm,ref in REFERENCES.items()]
    for p in pairs:
        pos = p["pos"]
        values = [scores[pos, p[k]] for k in ("backend", "reference")]
        p["official_item_scores"] = values
        if values[0] != values[1] and not p["numerical_tie_flip"]:
            p["hard_failures"].append("unexplained official-score difference")
    report = dict(pairs=pairs, tie_flips=sum(p["numerical_tie_flip"] for p in pairs),
                  warnings=sum(len(p["warnings"]) for p in pairs),
                  hard_failures=sum(len(p["hard_failures"]) for p in pairs),
                  max_logit_delta=max(p["max_logit_delta"] for p in pairs),
                  peak_mean_logit_delta=max(p["peak_mean_logit_delta"] for p in pairs),
                  costs=[dict(task=cfg["task"],pos=pos,arm=arm,seconds=r["seconds"],
                              allocated_gib=r["allocated_gib"],reserved_gib=r["reserved_gib"],
                              steps=len(r["tokens"]),cap_hit=r["cap_hit"]) for (pos,arm),r in records.items()])
    report["passed"] = report["hard_failures"] == 0
    return report


def finish(cfg, source, records):
    report = verdict(cfg, records, official_scores(cfg, source, records))
    (Path(cfg["output"])/"qualification.json").write_text(json.dumps(report, indent=2)+"\n")
    if report["hard_failures"]:
        raise ValueError("qualification halted; see qualification.json")
