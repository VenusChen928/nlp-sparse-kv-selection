"""Prepare and verify both stages in one container process, before any Slurm submission."""
import argparse
import csv
import json
import math
from contextlib import redirect_stdout
from pathlib import Path
from statistics import mean

from matrix import CELLS, DEV
from preflight import ROOT, dump, prepare, register, sha, spec, verify
from render import project

CAMPAIGN = ROOT/"artifacts"/"matched-h100-20261208b"
SMOKE = ROOT/"artifacts"/"e0-smoke-h100-20261208b-niah_multikey_2"
STAGES = ("e0", "dev")
E0_TASKS = ["niah_multikey_3","niah_multivalue","cwe","qa_1"]


def timings(legacy):
    data = json.loads((SMOKE/"smoke_diagnostics.json").read_text())
    assert sha(SMOKE/"config.json") == data["run"]["config_sha256"] and data["run"]["job_id"] == "25999160_0"
    assert sha(SMOKE/"items.jsonl") == "c2a07aefd1e048686c5ad3e22df408da54b4005ca2a810b9f3f9c107930b140a"
    times = {}
    for line in (SMOKE/"items.jsonl").read_text().splitlines():
        r = json.loads(line)
        times.setdefault(r["arm"],[]).append(r["seconds"])
    assert all(len(v)==2 for v in times.values()) and len(times)==10
    seconds = {k:mean(v) for k,v in times.items()}
    setup = 469 - sum(map(sum,times.values()))
    basis = project([SMOKE/"smoke_diagnostics.json"],legacy,anchor_preview=True)["cells"]
    per50 = {(c["task"],c["arm"]):c["seconds_for_50"] for c in basis}
    def arm_time(task, arm):
        if arm in ("all_visible","dense_reference"):
            anchor, pilot, ref = "all_visible", arm, "all_visible"
        elif arm.startswith("quest"):
            anchor, pilot, ref = "quest8", ("quest8" if arm=="quest_gather" else "quest_mask"), "quest_mask"
        else:
            anchor, ref = "snap_correct", "snap_correct"
            pilot = {"snap_gold":"needle_present", "snap_random":"needle_removed"}.get(arm,arm)
        return per50[task,anchor]/50 * seconds[pilot]/seconds[ref]
    return setup, arm_time


def resource_plan(task, estimate, stage):
    factor = 3 if task in ("niah_multivalue","cwe") else 2
    minutes = 5*math.ceil(factor*estimate/300)
    return dict(estimated_h100_seconds=round(estimate,2),time_limit=f"{minutes//60:02d}:{minutes%60:02d}:00",
                array_concurrency=4 if stage=="e0" else 6,
                dependency_rule="none" if stage=="e0" else "afterok:E0_array_master")


def preview():
    roots = json.loads((ROOT/"provenance/upstream.json").read_text())["local_roots_at_audit"]
    legacy = Path(roots["LEGACY_ROOT"])
    setup, arm_time = timings(legacy)
    CAMPAIGN.mkdir()
    for stage in STAGES:
        stage_dir = CAMPAIGN/stage
        stage_dir.mkdir()
        (stage_dir/"slurm_log").mkdir()
        cells = [(t,None) for t in E0_TASKS] if stage=="e0" else CELLS
        exp = "E0 qualification" if stage=="e0" else DEV
        with (stage_dir/"tasks.tsv").open("x") as table:
            for index,(task,arm) in enumerate(cells, start=int(stage=="e0")):
                c = spec(task,exp,arm)
                estimate = setup+len(c["item_positions"])*sum(arm_time(task,a) for a in c["arms"])
                schedule = resource_plan(task,estimate,stage)
                run_id = f"{stage}-matched-20261208b-{task}" + (f"-{arm}" if arm else "")
                dest = ROOT/"artifacts"/run_id
                with (stage_dir/f"preview-{index}.log").open("x") as log, redirect_stdout(log):
                    prepare(task,run_id,str(legacy/"RULER/data/RULER_50"),roots["MODEL_ROOT"],str(dest),exp,arm,schedule)
                print(index,task,dest/"config.json",sep="\t",file=table,flush=True)
                print(exp,index,task,arm or "paired",schedule["time_limit"],flush=True)
    paths = [path for stage in STAGES for path in [CAMPAIGN/stage/"tasks.tsv", *config_paths(stage)]]
    (CAMPAIGN/"review.sha256").write_text("".join(f"{sha(p)}  {p}\n" for p in paths))


def config_paths(stage):
    with (CAMPAIGN/stage/"tasks.tsv").open() as f:
        for fields in csv.reader(f,delimiter="\t"):
            yield Path(fields[2])


def check():
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        rows = list(csv.DictReader(f,delimiter="\t"))
    for stage in STAGES:
        configs = list(config_paths(stage))
        assert len(configs) == (4 if stage=="e0" else 28)
        for i,p in enumerate(configs, start=int(stage=="e0")):
            c = json.loads(p.read_text())
            assert c["array_index"] == i
            assert (c["experiment"]=="E0 qualification" and stage=="e0") or (c["experiment"]==DEV and stage=="dev")
            record, = [r for r in rows if r["run_id"] == c["run_id"]]
            assert record["status"]=="preflight_verified" and record["config_sha256"]==sha(p)
            assert record["code_revision"]==c["code_revision"] and Path(record["output_path"])==p.parent
            assert c["array_concurrency"] == (4 if stage=="e0" else 6)
            print(dump(c),flush=True)
            verify(c)


def set_jobs(stage, job):
    if not job.isdecimal():
        raise ValueError("invalid array job ID")
    for path in config_paths(stage):
        c = json.loads(path.read_text())
        register(c,"submitted",f"{job}_{c['array_index']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("preview","check","registered"))
    parser.add_argument("--stage",choices=STAGES)
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.mode=="preview":
        preview()
    elif args.mode=="check":
        check()
    else:
        set_jobs(args.stage,args.job)
