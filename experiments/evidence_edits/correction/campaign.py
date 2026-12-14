"""Register the ten approved repair elements against their original run configurations."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "experiments/matched_replay"))
from preflight import git, model_files, register, sha

MK = "niah_multikey_3"
ARM = ("snap_gold", "snap_random")
PARENTS = ([f"dev-matched-20261209a-{MK}-{a}" for a in ARM]
           + [f"confirm-20261210a-{MK}-{a}-s{s}" for a in ARM for s in range(3)]
           + [f"dev-e5needle-20261210a-{MK}-snap_gold_needle", "dev-e5qa-20261210a-qa_1-snap_gold-s0"])
BATCH = ROOT / "artifacts/e5-correction-20261211"
GEOMETRY = ROOT / "results/posthoc/x2-geometry.json"
HISTORICAL = ROOT / "results/gold_evidence/eviction-audit/historical-items.csv"
SEALED = ROOT / "provenance/splits/fixed150-128k/manifest.json"
INPUT = ROOT / "artifacts/inputs/fixed150-128k"
POLICY = "lowest_eligible_pooled_vote"


def resolve(i, revision):
    prior = ROOT / "artifacts" / PARENTS[i]
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        entry, = [r for r in csv.DictReader(f, delimiter="\t") if r["run_id"] == prior.name]
    parent_sha = sha(prior / "config.json")
    assert entry["status"] == "official_scored" and parent_sha == entry["config_sha256"]
    cfg = json.loads((prior / "config.json").read_bytes())
    assert (cfg["run_id"], cfg["code_revision"], cfg["output"]) == (prior.name, entry["code_revision"], str(prior))
    fresh = 2 <= i < 8
    arm = cfg["arms"][0]
    task = cfg["task"]
    positions = list(range(50 * ((i-2) % 3), 50 * ((i-2) % 3 + 1))) if fresh else list(range(50))
    assert positions == cfg["item_positions"] == cfg["label_positions"]
    assert cfg["split"] == ("RULER_fixed150_confirmation" if fresh else "RULER_50_development")
    source = Path(cfg["data_root"]) / task / "131072.jsonl"
    assert sha(source) == cfg["data_sha256"]
    manifest = (SEALED if fresh else ROOT / "provenance/ruler50_manifest.json")
    assert sha(source.parents[1] / "manifest.json") == sha(manifest) == cfg["manifest_sha256"] == entry["manifest_sha256"]
    with source.open() as stream:
        actual = {}
        for p, line in enumerate(stream):
            if p in positions:
                row = json.loads(line)
                actual[str(p)] = [row["index"], hashlib.sha256(row["input"].encode()).hexdigest()]
    assert actual == cfg["input_identities"]
    if fresh:
        assert source.parents[1] == INPUT and sha(SEALED) == (SEALED.parent / "SHA256SUMS").read_text().split()[0]
        sealed = json.loads(SEALED.read_bytes())
        panel = sealed["panels"][task]
        assert not sealed["missing"] and len(panel["rows"]) == 150 and panel["data_sha256"] == sha(source)
        for p in positions:
            identity = panel["rows"][p]
            assert identity["subset_position"] == p and actual[str(p)] == [identity["source_index"], identity["input_sha256"]]
    assert cfg["length"] == 131072 and cfg["n"] == 50 and cfg["seed"] == 42
    assert (cfg["prompt_limit"], cfg["snap_voted"], cfg["snap_protected"], cfg["budget"]) == (1920, 1888, 32, 2048)
    assert cfg["model_root"] == cfg["tokenizer_root"] and cfg["prompt_mode"] == "chat_with_answer_prefix"
    assert cfg["docs/design"] == "unified_replay" and cfg["sparse_backend"] == "mask" and cfg["score"] == "official_per_item"
    assert (cfg["gpu"], cfg["time_limit"], cfg["container_sif"], cfg["container_overlay"]) == (
        "h100:1", "02:00:00", os.environ["SIF_PATH"], os.environ["OVERLAY_PATH"])
    assert cfg["model_files"] == model_files()
    for name, h in cfg["model_files"].items():
        assert sha(Path(cfg["model_root"]) / name) == h
    pins = {r["use"]:r["sha256"] for r in json.loads((ROOT / "provenance/upstream.json").read_bytes())["files"]}
    assert sha(cfg["evaluator"]) == pins["official_evaluator"] and sha(cfg["metric"]) == pins["official_metric"]
    assert sha(Path(cfg["qa_root"]) / "squad_gold.json") == pins["qa1_document_labels"]
    for name, h in cfg["code_files"].items():
        if name.startswith("baselines/"):
            assert sha(ROOT / name) == h
    paths = sorted({*cfg["code_files"], "kv_selection/prefix_masks.py", "kv_selection/posthoc_masks.py",
                    *(str(p.relative_to(ROOT)) for p in HERE.iterdir() if p.suffix in (".sh", ".py"))})
    split = "confirm" if fresh else "dev"
    chunk = f"-s{(i-2)%3}" if fresh else ""
    rid = f"{split}-e5fix-20261211-{task}-{arm}{chunk}"
    output = ROOT / "artifacts" / rid
    cfg.update(run_id=rid, parent_run_id=prior.name, parent_config_sha256=parent_sha, output=str(output),
               evaluation_root=str(output / "official"), array_index=i, array_concurrency=10, dependency_rule=None,
               code_revision=revision, code_files={name:sha(ROOT / name) for name in paths},
               plan_sha256=sha(ROOT / "archive/WORKSPACE_PLAN.md"), eviction_policy=POLICY,
               historical_audit_sha256=sha(HISTORICAL), geometry_sha256=sha(GEOMETRY))
    return cfg


def validate(cfg):
    assert cfg == resolve(cfg["array_index"], cfg["code_revision"]), "Registered run pins or settings changed"


def prepare(data, output):
    assert data.resolve() == INPUT and output.resolve() == BATCH
    assert not git("status", "--porcelain", "--", "baselines","kv_selection", "experiments", "analysis", "docs/design", "results", "archive/WORKSPACE_PLAN.md")
    revision = git("rev-parse", "HEAD")
    configs = [resolve(i, revision) for i in range(len(PARENTS))]
    assert len({c["run_id"] for c in configs}) == 10 and sum(c["n"] for c in configs) == 500
    if (output / "dispatch-claim").exists():
        raise ValueError("Campaign already dispatched")
    output.mkdir(exist_ok=True)
    (output / "slurm_log").mkdir(exist_ok=True)
    with (output / "tasks.tmp").open("w") as f:
        for cfg in configs:
            path = Path(cfg["output"]) / "config.json"
            if path.exists():
                assert json.loads(path.read_bytes()) == cfg
                with (ROOT / "provenance/runs/registry.tsv").open() as registry:
                    r, = [r for r in csv.DictReader(registry, delimiter="\t") if r["run_id"] == cfg["run_id"]]
                assert r["status"] == "preflight_verified" and sha(path) == r["config_sha256"]
            else:
                register(cfg, "preflight_verified", create=True)
            print(cfg["array_index"], cfg["task"], path, sep="\t", file=f)
    (output / "tasks.tmp").replace(output / "tasks.tsv")
    print(f"Validated all 500 registrations at {revision}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    prepare(a.input, a.output)
