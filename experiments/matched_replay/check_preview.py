"""Recheck the reviewed config and record Slurm array assignments."""
import argparse
import csv
import json
from pathlib import Path
from preflight import ROOT, register, sha, verify

p=argparse.ArgumentParser()
p.add_argument("path",type=Path)
p.add_argument("--submitted",type=int)
args=p.parse_args()
if args.submitted:
    with args.path.open() as f:
        for i,task,path in csv.reader(f,delimiter="\t"):
            cfg=json.loads(Path(path).read_text())
            assert cfg["array_index"]==int(i) and cfg["task"]==task
            register(cfg,"submitted",f"{args.submitted}_{i}")
else:
    cfg=json.loads(args.path.read_text())
    print(args.path.read_text(),flush=True)
    verify(cfg)
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        record, = [r for r in csv.DictReader(f, delimiter="\t") if r["run_id"] == cfg["run_id"]]
    assert record["status"] == "preflight_verified" and record["config_sha256"] == sha(args.path)
    assert Path(record["output_path"]) == args.path.parent
