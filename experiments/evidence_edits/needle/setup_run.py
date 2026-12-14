"""Register the two development-only needle elements against the historical Gold configuration."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments/matched_replay"))
from preflight import git, register, sha

HERE = Path(__file__).resolve().parent
TASK = "niah_multikey_3"
PARENT = "dev-matched-20261209a-niah_multikey_3-snap_gold"
FIT = ROOT / "results/gold_evidence/multikey3-sentence-fit.csv"
ARMS = ("snap_gold", "snap_gold_needle")


def resolve(index, revision):
    meta, = [r for r in json.loads((ROOT / "results/matched_development/provenance.json").read_bytes())["runs"]
             if r["run_id"] == PARENT]
    parent = ROOT / "artifacts" / PARENT
    cfg = json.loads((parent / "config.json").read_bytes())
    assert sha(parent / "config.json") == meta["config_sha256"]
    assert sha(parent / "items.jsonl") == meta["traces_sha256"]
    data = Path(cfg["data_root"])
    assert data == Path(json.loads((ROOT / "provenance/upstream.json").read_bytes())["local_roots_at_audit"]["LEGACY_ROOT"]) / "RULER/data/RULER_50"
    assert sha(data / "manifest.json") == sha(ROOT / "provenance/ruler50_manifest.json") == meta["manifest_sha256"] == cfg["manifest_sha256"]
    assert sha(data / TASK / "131072.jsonl") == cfg["data_sha256"] == meta["data_sha256"]
    assert cfg["item_positions"] == cfg["label_positions"] == list(range(50))
    assert cfg["task"] == TASK and cfg["arms"] == ["snap_gold"] and cfg["split"] == "RULER_50_development"
    assert cfg["snap_voted"] == 1888 and cfg["snap_protected"] == 32 and cfg["length"] == 131072
    assert cfg["prompt_mode"] == "chat_with_answer_prefix" and cfg["cap"] == 128 and cfg["seed"] == 42
    assert not cfg.get("restoration_policy") and cfg["sparse_backend"] == "mask"
    assert cfg["container_sif"] == os.environ["SIF_PATH"] and cfg["container_overlay"] == os.environ["OVERLAY_PATH"]
    assert sha(ROOT / "provenance/model.sha256") == cfg["model_manifest_sha256"]
    assert cfg["model_root"] == cfg["tokenizer_root"]
    for name, digest in cfg["model_files"].items():
        assert sha(Path(cfg["model_root"]) / name) == digest, name
    with FIT.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 50
    for p, row in enumerate(rows):
        assert cfg["input_identities"][str(p)] == [int(row["source_index"]), row["input_sha256"]]
        assert int(row["subset_position"]) == p and 0 < int(row["sentence_tokens"]) <= cfg["snap_voted"]
    arm = ARMS[index]
    rid = "dev-e5needle-20261210a-" + TASK + "-" + arm
    out = ROOT / "artifacts" / rid
    paths = sorted({*cfg["code_files"], *(str(p.relative_to(ROOT)) for p in HERE.glob("*.py")),
                    str((HERE / "job.sh").relative_to(ROOT))})
    for name in paths:
        if name.startswith("baselines/"):
            assert sha(ROOT / name) == cfg["code_files"][name], name
    cfg.update(run_id=rid, arms=[arm], output=str(out), evaluation_root=str(out / "official"),
               array_index=index, array_concurrency=2, code_revision=revision,
               code_files={name:sha(ROOT / name) for name in paths}, estimated_h100_seconds=2184,
               plan_sha256=sha(ROOT / "archive/WORKSPACE_PLAN.md"), alignment_sha256=sha(ROOT / "experiments/ALIGNMENT.md"),
               parent_run_id=PARENT, parent_config_sha256=meta["config_sha256"], parent_items_sha256=meta["traces_sha256"],
               fit_sha256=sha(FIT), diagnostic="value-only logging repeat" if index == 0 else "nested whole-needle restoration")
    return cfg


def validate(cfg):
    assert cfg == resolve(cfg["array_index"], cfg["code_revision"]), "run inputs or configuration changed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    assert args.output.resolve().parent == ROOT / "artifacts"
    assert not git("status", "--porcelain", "--", "baselines","kv_selection", "experiments", str(FIT), "docs/design")
    configs = [resolve(i, git("rev-parse", "HEAD")) for i in range(len(ARMS))]
    assert args.input.resolve() == Path(configs[0]["data_root"])
    assert not any(Path(c["output"]).exists() for c in configs)
    args.output.mkdir()
    (args.output / "slurm_log").mkdir()
    with (args.output / "tasks.tsv").open("x") as f:
        for c in configs:
            register(c, "preflight_verified", create=True)
            print(c["array_index"], TASK, Path(c["output"]) / "config.json", sep="\t", file=f)
            print(c["array_index"], c["run_id"], sha(Path(c["output"]) / "config.json"), flush=True)


if __name__ == "__main__":
    main()
