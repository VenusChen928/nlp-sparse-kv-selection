"""Estimate the 28-cell panel from observed per-item smoke times and native proxies."""
import argparse
import json
from pathlib import Path
from statistics import mean

from preflight import ROOT, sha

# Core development arm counts match the frozen 128K matrix. E0-only backends
# do not contribute, and each task's shared anchors are counted once.
ANCHORS = ("all_visible", "snap_correct", "quest8")
EXTRAS = {
    "niah_multikey_2": ("snap_blind","snap_mismatched"),
    "niah_multivalue": ("quest_frozen",),
    "niah_multikey_3": ("quest16","snap_gold","snap_random"),
    "niah_single_3": ("quest16",),
    "cwe": ("snap_blind",),
    "qa_1": ("snap_blind","quest_frozen"),
}


def project(summaries, legacy, anchor_preview=False):
    provenance = json.loads((ROOT/"provenance/upstream.json").read_text())
    files = {r["use"]:r for r in provenance["files"]}
    wall = {}
    for source in ("time_fullkv","time_snapkv","time_quest_page8"):
        spec=files[source]
        path=legacy/spec["path"]
        assert sha(path)==spec["sha256"]
        for record in map(json.loads,path.read_text().splitlines()):
            if record["context_length_target"]==131072 and record["subset"] in EXTRAS:
                assert record["num_ok"]==50
                wall[source,record["subset"]]=record["dataset_wall_time_sec_this_process"]
    measured = {}
    for summary in summaries:
        data=json.loads(summary.read_text())
        for r in data["costs"]:
            arm = r["arm"]
            if data.get("run", {}).get("experiment") == "E0 smoke":
                if arm == "quest8":
                    continue  # The smoke quest8 arm used gather.
                if arm == "quest_mask":
                    arm = "quest8"
            key=r["task"],arm,r["pos"]
            if key in measured:
                raise ValueError(f"duplicate timing record: {key}")
            measured[key]=r["seconds"]
    if anchor_preview:
        source_for = dict(zip(ANCHORS, ("time_fullkv", "time_snapkv", "time_quest_page8")))
        calibration = {}
        for arm, source in source_for.items():
            times = [measured["niah_multikey_2", arm, pos] for pos in (0, 1)]
            calibration[arm] = mean(times) * 50 / wall[source, "niah_multikey_2"]
        cells = [dict(task=task, arm=arm, seconds_for_50=wall[source,task]*calibration[arm])
                 for task in EXTRAS for arm, source in source_for.items()]
        return dict(generations=900, cells=cells, scale_by_arm=calibration,
                    gpu_hours=sum(c["seconds_for_50"] for c in cells)/3600)
    if not (any(t=="qa_1" for t,_,_ in measured) and
            any(t in ("cwe","niah_multivalue") for t,_,_ in measured)):
        raise ValueError("short- and long-answer H100 measurements are required for an updated estimate")
    rows=[]
    for task,extras in EXTRAS.items():
        for arm in ANCHORS+extras:
            observed=[v for (t,a,_),v in measured.items() if (t,a)==(task,arm)]
            proxy="time_fullkv" if arm=="all_visible" else ("time_quest_page8" if arm.startswith("quest") else "time_snapkv")
            seconds=50*mean(observed) if observed else wall[proxy,task]
            rows.append(dict(task=task,arm=arm,n_timed=len(observed),seconds_for_50=seconds,
                             timing_source="H100 E0 smoke" if observed else proxy))
    assert len(rows)==28
    return {"cells":rows,"generations":50*len(rows),"gpu_hours":sum(r["seconds_for_50"] for r in rows)/3600}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--summaries",nargs="+",type=Path,required=True)
    p.add_argument("--legacy-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--anchor-preview",action="store_true")
    args=p.parse_args()
    args.output.write_text(json.dumps(project(args.summaries,args.legacy_root,args.anchor_preview),indent=2)+"\n")
