"""Register the final two development-only RQ3 prefix controls."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

from precheck import CERT, ROOT, SOURCES, TASKS, parent, sha

sys.path.insert(0, str(ROOT / "experiments/matched_replay"))
from preflight import git, register


def validate(cfg):
    task = TASKS[cfg["array_index"]]
    assert cfg["task"] == task and cfg["split"] == "RULER_50_development"
    assert cfg["n"] == 50 and cfg["item_positions"] == cfg["label_positions"] == list(range(50))
    assert (cfg["length"], cfg["snap_voted"], cfg["snap_protected"], cfg["prompt_limit"]) == (131072,1888,32,1920)
    assert cfg["eviction_policy"] == "lowest_eligible_pooled_vote"
    assert cfg["parent_run_id"] == parent(task) and sha(CERT) == cfg["mask_certificate_sha256"]
    assert sha(Path(cfg["data_root"]) / task / "131072.jsonl") == cfg["data_sha256"]
    assert sha(Path(cfg["data_root"]) / "manifest.json") == cfg["manifest_sha256"]
    assert (cfg["container_sif"], cfg["container_overlay"]) == (os.environ["SIF_PATH"], os.environ["OVERLAY_PATH"])
    for name, digest in cfg["code_files"].items():
        assert sha(ROOT / name) == digest, name
    for name, digest in cfg["model_files"].items():
        assert sha(Path(cfg["model_root"]) / name) == digest, name
    parent_config = Path(cfg["output"]).parent / parent(task) / "config.json"
    assert sha(parent_config) == cfg["parent_config_sha256"]
    assert all(cfg["input_identities"][str(r["pos"])][1] == r["input_sha256"] for r in json.loads(CERT.read_bytes())[task])


def prepare(runs, output):
    assert output == runs / "rq3-prefix-20261212" and runs == ROOT / "artifacts"
    if (output / "dispatch-claim").exists():
        raise ValueError("Already dispatched")
    output.mkdir(exist_ok=True)
    (output / "slurm_log").mkdir(exist_ok=True)
    assert not git("status","--porcelain","--","baselines","kv_selection","experiments","docs/design","results/gold_evidence/final-prefix")
    pins = {r["run_id"]:r for r in json.loads(SOURCES.read_bytes())}
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    tasks = []
    for i, task in enumerate(TASKS):
        pid = parent(task)
        pcfg = runs / pid / "config.json"
        digest = sha(pcfg)
        assert digest == registry[pid]["config_sha256"] == pins[pid]["config_sha256"]
        assert registry[pid]["status"] == "official_scored"
        cfg = json.loads(pcfg.read_bytes())
        rid = f"dev-rq3prefix-20261212-{task}-snap_gold_corrected_prefix"
        revision = git("rev-parse","HEAD")
        paths = [name for folder in ("baselines","kv_selection", "experiments/matched_replay","experiments/evidence_edits/final_prefix")
                 for name in git("ls-files",folder).splitlines()]
        cfg.update(run_id=rid, parent_run_id=pid, parent_config_sha256=digest, experiment="Matched development",
                   arms=["snap_gold_corrected_prefix"], output=str(runs/rid), evaluation_root=str(runs/rid/"official"),
                   array_index=i, array_concurrency=2, dependency_rule=None, code_revision=revision,
                   code_files={name:sha(ROOT/name) for name in paths}, plan_sha256=sha(ROOT/"archive/WORKSPACE_PLAN.md"),
                   parent_items_sha256=pins[pid]["retained_files"]["items.jsonl"],
                   diagnostic="Corrected Gold with the complete common RQ3 prefix",
                   estimated_h100_seconds=(1266 if task == "qa_1" else 2266), mask_certificate_sha256=sha(CERT))
        validate(cfg)
        register(cfg,"preflight_verified",create=True)
        tasks.append(f"{i}\t{task}\t{runs/rid/'config.json'}\n")
    (output/"tasks.tsv").write_text("".join(tasks))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    prepare(a.runs.resolve(),a.output.resolve())
