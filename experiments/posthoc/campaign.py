"""Resolve and register the two approved post hoc development arrays."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "experiments/e0_replay"))
from preflight import git, register, sha, model_files

SINGLE, MK2, MK3 = "niah_single_3", "niah_multikey_2", "niah_multikey_3"
MAP = {"x1": [(t, "quest_frozen") for t in (SINGLE, MK2, MK3)],
       "x23": [(t, a) for t in ("qa_1", MK3) for a in ("snap_g_only", "snap_g_random")]
              + [(t, "snap_dense01") for t in (SINGLE, MK2)]}
GEOMETRY = ROOT / "results/posthoc/x2-geometry.json"


def batch(stage):
    return ROOT / "artifacts" / f"posthoc-{stage}-20261211"


def resolve(stage, i, revision, data):
    task, arm = MAP[stage][i]
    parent = "dev-matched-20261209a-" + task + ("-quest8" if stage=="x1" else "-snap_correct")
    meta, = [r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"]
             if r["run_id"] == parent]
    path = ROOT/"artifacts"/parent/"config.json"
    assert sha(path) == meta["config_sha256"]
    c = json.loads(path.read_bytes())
    assert c["split"] == "RULER_50_development" and c["item_positions"] == c["label_positions"] == list(range(50))
    assert data.resolve() == Path(c["data_root"]) and c["n"] == 50 and c["length"] == 131072
    assert sha(data/"manifest.json") == c["manifest_sha256"] == meta["manifest_sha256"]
    assert sha(data/task/"131072.jsonl") == meta["data_sha256"] == c["data_sha256"]
    with (data/task/"131072.jsonl").open() as f:
        ids = {str(j):[row["index"], hashlib.sha256(row["input"].encode()).hexdigest()]
               for j,row in enumerate(map(json.loads,f))}
    assert ids == c["input_identities"]
    assert model_files() == c["model_files"]
    for file, digest in c["model_files"].items():
        assert sha(Path(c["model_root"])/file) == digest
    rid = f"dev-posthoc-20261211-{task}-{arm}"
    out = ROOT / "artifacts" / rid
    files = set(c["code_files"])
    files.update("experiments/posthoc/"+n for n in ("campaign.py","dispatch.py","job.sh"))
    if stage == "x1":
        ref = ROOT/"artifacts/dev-matched-20261209a-niah_multivalue-quest_frozen/config.json"
        base = json.loads(ref.read_bytes())
        assert all(base[k] == c[k] for k in ("quest_dense_layers","quest_default_page","quest_estimator","quest_mandatory","budget","reserve","prompt_limit","replay","sparse_backend"))
        c["quest_page_sizes"] = {"quest_frozen":8}
    else:
        files.update(["experiments/posthoc/extended.py","src/kv_selection/posthoc_masks.py"])
        if arm in ("snap_g_only","snap_g_random"):
            c["geometry_sha256"] = sha(GEOMETRY)
            c["random_seed"] = 42
    c.update(run_id=rid, arms=[arm], output=str(out), evaluation_root=str(out/"official"), posthoc_stage=stage,
             code_revision=revision, array_index=i, parent_run_id=parent, parent_config_sha256=meta["config_sha256"],
             code_files={f:sha(ROOT/f) for f in sorted(files)}, plan_sha256=sha(ROOT/"WORKSPACE_PLAN.md"),
             array_concurrency=9,time_limit="02:00:00",dependency_rule=None, post_hoc_exploratory=True)
    return c


def prepare(stage,data,output):
    assert output.resolve() == batch(stage)
    paths = ["experiments/posthoc", "src", "protocol/decisions.md"]
    if stage == "x23":
        paths.append(str(GEOMETRY))
    assert not git("status","--porcelain","--",*paths)
    rev = git("rev-parse","HEAD")
    configs = [resolve(stage,i,rev,data) for i in range(len(MAP[stage]))]
    output.mkdir()
    (output/"slurm_log").mkdir()
    with (output/"tasks.tsv").open("x") as f:
        for c in configs:
            register(c,"preflight_verified",create=True)
            print(c["array_index"],c["task"],Path(c["output"])/"config.json",sep="\t",file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage",choices=MAP)
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    prepare(a.stage,a.input,a.output)
