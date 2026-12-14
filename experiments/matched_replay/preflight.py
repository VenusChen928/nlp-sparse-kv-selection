"""Resolve, verify and register one two-item E0 task before Slurm submission."""
import argparse
import csv
import difflib
import fcntl
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from matrix import CELLS, DEV, EXTRAS, MATCHED

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "baselines"
sys.path.insert(0,str(NATIVE))
from RULER.pred_pipeline.official_settings import RULER_MAX_NEW_TOKENS


def sha(path):
    path = Path(path).resolve()
    stat = path.stat()
    return _file_digest(path, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


@lru_cache(maxsize=1024)
def _file_digest(path, *identity):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args],text=True).strip()


def dump(obj):
    return json.dumps(obj,indent=2,sort_keys=True)+"\n"


def spec(task, experiment="E0 smoke", arm=None):
    blocks = (ROOT/"experiments/ALIGNMENT.md").read_text().split("```json\n")[1:]
    contract, qualification = [json.loads(b.split("\n```")[0]) for b in blocks]
    if experiment == DEV:
        if (task, arm) not in CELLS:
            raise ValueError(f"outside frozen development matrix: {task} {arm}")
        contract.pop("common_arms")
        contract.pop("extra_arms")
        contract.update(experiment=DEV, task=task, arms=[arm], tasks=list(EXTRAS),
                        sparse_backend="mask", score="official_per_item",
                        item_positions=list(range(50)), label_positions=list(range(50)))
        contract["caps"]["niah_single_3"] = RULER_MAX_NEW_TOKENS["default"]
        return contract
    if experiment == "E0 qualification":
        contract.update(qualification)
        contract["item_positions"] = contract.pop("qualification_positions")[task]
    elif experiment != "E0 smoke":
        raise ValueError(f"unknown stage: {experiment}")
    if task not in contract["tasks"]:
        raise ValueError("outside approved E0 tasks")
    common = contract.pop("common_arms")
    extras = contract.pop("extra_arms")
    contract["arms"] = common + extras[task]
    contract["task"] = task
    return contract


def verify(config):
    if config["experiment"] in MATCHED[1:]:
        from followup import verify_followup
        return verify_followup(config)
    task = config["task"]
    dev = config["experiment"] == DEV
    expected = spec(task, config["experiment"], config["arms"][0] if dev else None)
    actual = {key:config[key] for key in expected}
    diff = list(difflib.unified_diff(dump(expected).splitlines(),dump(actual).splitlines(),
                                     "ALIGNMENT.md","resolved"))
    if diff:
        raise ValueError("\n".join(diff))
    if dev:
        assert config["item_positions"] == config["label_positions"] == list(range(50))
        assert config["array_index"] == CELLS.index((task, config["arms"][0]))
    else:
        assert 2 <= len(set(config["item_positions"])) == len(config["item_positions"]) <= 3
        assert config["label_positions"] == list(range(5))
        assert config["array_index"] == config["tasks"].index(task)
    assert config["n"] == len(config["item_positions"]) and config["label_n"] == len(config["label_positions"])
    assert config["prompt_limit"] == config["budget"]-config["reserve"] == 1920
    assert config["snap_voted"] + config["snap_protected"] == config["prompt_limit"]
    assert config["snap_protected"] == config["snap_window"] == 32 and config["snap_voted"] == 1888
    assert config["length"] == 131072 and config["seed"] == 42
    assert config["caps"] == {t:RULER_MAX_NEW_TOKENS.get(t,RULER_MAX_NEW_TOKENS["default"])
                               for t in config["tasks"]}
    assert config["cap"] == config["caps"][task]
    assert config["quest_page_sizes"] == {
        arm: 16 if arm == "quest16" else 8 for arm in config["arms"] if arm.startswith("quest")
    }
    roots = json.loads((ROOT/"provenance/upstream.json").read_text())
    inputs = {x["use"]:x for x in roots["files"]}
    data = Path(config["data_root"])
    # Check the development root *before* opening any data files.
    legacy = Path(roots["local_roots_at_audit"]["LEGACY_ROOT"])
    assert data.resolve() == (legacy/"RULER/data/RULER_50").resolve()
    assert sha(ROOT/"provenance/ruler50_manifest.json") == sha(data/"manifest.json") == inputs["benchmark_subset_manifest"]["sha256"] == config["manifest_sha256"]
    cell, = [c for c in json.loads((data/"manifest.json").read_text())["files"]
             if c["dataset"]==task and c["context_length"]==131072]
    datafile = data/task/"131072.jsonl"
    assert datafile.resolve() == datafile and sha(datafile) == cell["output_sha256"] == config["data_sha256"]
    positions = set(config["label_positions"]) | set(config["item_positions"])
    identities = {}
    with datafile.open() as f:
        for pos,line in enumerate(itertools.islice(f,max(positions)+1)):
            if pos not in positions:
                continue
            row = json.loads(line)
            assert row["task"] == task and row["index"] == cell["source_indices"][pos]
            identities[str(pos)] = [row["index"],hashlib.sha256(row["input"].encode()).hexdigest()]
    assert identities == config["input_identities"] and len(identities) == len(positions)
    checkpoint = Path(config["model_root"])
    assert checkpoint == Path(roots["local_roots_at_audit"]["MODEL_ROOT"]) == Path(config["tokenizer_root"])
    assert checkpoint.name == config["model"] and config["dtype"] == "bfloat16"
    for name,digest in config["model_files"].items():
        assert sha(checkpoint/name) == digest, name
    assert sha(ROOT/"provenance/model.sha256") == config["model_manifest_sha256"]
    assert config["model_files"] == model_files()
    assert sha(Path(config["qa_root"])/"squad_gold.json") == inputs["qa1_document_labels"]["sha256"]
    assert sha(config["evaluator"]) == inputs["official_evaluator"]["sha256"]
    assert sha(config["metric"]) == inputs["official_metric"]["sha256"]
    assert sha(ROOT/"experiments/ALIGNMENT.md") == config["alignment_sha256"]
    if dev:
        assert sha(ROOT/"archive/WORKSPACE_PLAN.md") == config["plan_sha256"]
        if (task, config["arms"][0]) == ("niah_single_3","snap_correct"):
            assert sha(ROOT/"results/failure_analysis/single3_snap_uuid_errors.csv") == config["native_errors_sha256"]
    for name,digest in config["code_files"].items():
        assert sha(ROOT/name) == digest, name
    assert config["output"] == str(ROOT/"artifacts"/config["run_id"])
    print("ALIGNMENT.md diff: empty. Checkpoint, tokenizer, inputs, limits, code and evaluation verified.",flush=True)


def model_files():
    return {name:digest for digest,name in (s.split() for s in (ROOT/"provenance/model.sha256").read_text().splitlines())}


FIELDS = "run_id experiment arm split config_sha256 manifest_sha256 code_revision seed output_path status job_id".split()


def register(c, status, job="-", create=False):
    path = ROOT/"provenance/runs/registry.tsv"
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with path.open() as f:
            rows = list(csv.DictReader(f,delimiter="\t"))
        found = [r for r in rows if r["run_id"] == c["run_id"]]
        if create:
            if found or Path(c["output"]).exists():
                raise ValueError("run ID or output directory already exists")
            Path(c["output"]).mkdir()
            (Path(c["output"])/"config.json").write_text(dump(c))
            arm_label = c["arms"][0]+"-"+c["task"] if c["experiment"] in MATCHED else "paired-"+c["task"]
            entry = dict(zip(FIELDS,[c["run_id"],c["experiment"],arm_label,c["split"],
                         sha(Path(c["output"])/"config.json"),c["manifest_sha256"],c["code_revision"],
                         c["seed"],c["output"],status,job]))
            rows.append(entry)
        else:
            entry, = found
            if entry["config_sha256"] != sha(Path(c["output"])/"config.json"):
                raise ValueError("registered config hash differs")
            if status == "submitted" and entry["status"] != "preflight_verified":
                return
            entry["status"] = status
            if job != "-":
                entry["job_id"] = job
        with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False,newline="") as f:
            writer = csv.DictWriter(f,fieldnames=FIELDS,delimiter="\t",lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(f.name,path)


def prepare(task, run_id, data, model, output, experiment, arm=None, schedule=None):
    if not re.fullmatch(r"(e0|dev)-[a-z0-9_-]+", run_id) or Path(output) != ROOT/"artifacts"/run_id:
        raise ValueError("invalid run destination")
    account = os.environ.get("SLURM_ACCOUNT")
    if not account:
        raise ValueError("set SLURM_ACCOUNT")
    # Pin the actual source files to the revision before creating any run.
    paths = ["baselines","kv_selection","experiments","tests","docs/design","provenance"]
    if git("status","--porcelain","--",*paths):
        raise ValueError("commit the run implementation and protocol first")
    c = spec(task, experiment, arm)
    manifest = ROOT/"provenance/ruler50_manifest.json"
    cell, = [x for x in json.loads(manifest.read_text())["files"] if x["dataset"]==task and x["context_length"]==131072]
    qroot = Path(data).parent/"qa_sources"
    evalroot = NATIVE/"RULER/data/official/tools/nvidia_ruler_main_38da79d/scripts/eval"
    files = git("ls-files","kv_selection","baselines","experiments/matched_replay","tests").splitlines()
    expected_data = Path(json.loads((ROOT/"provenance/upstream.json").read_text())["local_roots_at_audit"]["LEGACY_ROOT"])/"RULER/data/RULER_50"
    assert Path(data).resolve() == expected_data.resolve()
    positions = set(c["item_positions"] + c["label_positions"])
    identities = {}
    with (expected_data/task/"131072.jsonl").open() as f:
        for pos, line in enumerate(itertools.islice(f,max(positions)+1)):
            if pos in positions:
                row = json.loads(line)
                identities[str(pos)] = [row["index"],hashlib.sha256(row["input"].encode()).hexdigest()]
    c.update(run_id=run_id, input_identities=identities,model_root=model,tokenizer_root=model,data_root=data,qa_root=str(qroot),
             output=output, code_revision=git("rev-parse","HEAD"),manifest_sha256=sha(manifest),
             code_files={f:sha(ROOT/f) for f in files if not f.endswith(".md")},
             alignment_sha256=sha(ROOT/"experiments/ALIGNMENT.md"),data_sha256=cell["output_sha256"],
             model_manifest_sha256=sha(ROOT/"provenance/model.sha256"),model_files=model_files(),
             cap=c["caps"][task],n=len(c["item_positions"]),label_n=len(c["label_positions"]),evaluator=str(evalroot/"evaluate.py"),
             metric=str(evalroot/"synthetic/constants.py"),evaluation_root=str(Path(output)/"official"),
             backend="sdpa_dense",partition="h100_tandon",account=account,
             gpu="h100:1",cpus_per_task=8,host_memory_gib=128,time_limit="02:00:00",
             array_index=c["tasks"].index(task),container_sif=os.environ["SIF_PATH"],container_overlay=os.environ["OVERLAY_PATH"],
             container_env="kvrouter",quest_page_sizes={a:16 if a=="quest16" else 8 for a in c["arms"] if a.startswith("quest")},
             final_token_position="actual_prompt_tokens-1",snap_protection="final_32_original_prompt_positions",
             quest_mandatory="last_aligned_16_block_valid_prompt_and_all_generated")
    if experiment == DEV:
        c.update(array_index=CELLS.index((task,arm)),plan_sha256=sha(ROOT/"archive/WORKSPACE_PLAN.md"))
        if (task,arm) == ("niah_single_3","snap_correct"):
            c["native_errors_sha256"] = sha(ROOT/"results/failure_analysis/single3_snap_uuid_errors.csv")
    if schedule is not None:
        c.update(schedule)
    print(dump(dict(c, account="<slurm-account>")),flush=True)
    verify(c)
    register(c,"preflight_verified",create=True)
    (Path(output)/"preflight.txt").write_text("Resolved config printed. ALIGNMENT.md diff empty. All verified checks passed. Unique run ID reserved.\n")
    print("Unique E0 run registered:",run_id,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("task")
    parser.add_argument("run_id")
    parser.add_argument("--experiment", choices=["E0 smoke","E0 qualification"], default="E0 smoke")
    for key in ("data","model","output"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args()
    prepare(args.task,args.run_id,args.data,args.model,args.output,args.experiment)
