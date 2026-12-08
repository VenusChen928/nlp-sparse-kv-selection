"""Recheck the reviewed config and record Slurm array assignments."""
import argparse
import csv
import json
from pathlib import Path
from preflight import register, verify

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
