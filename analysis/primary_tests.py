"""Run the frozen five-test family on complete, identity-verified matched replay outputs."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from matched_development import CONTRASTS, ROOT, paired, read_run, sha, write_table
from seal_confirmation import NAME, SPLIT

PRIMARY = [(exp,task,a,b) for exp,purpose,task,a,b in CONTRASTS if purpose=="primary"]
ARMS = {(t,arm) for _,t,a,b in PRIMARY for arm in (a,b)}
DRAWS = 10000


def sign_permutation(deltas):
    rng = np.random.default_rng(42)
    signs = rng.choice([-1,1], size=(DRAWS,len(deltas)))
    exceedances = (np.abs((signs*deltas).sum(axis=1)) >= abs(deltas.sum())).sum()
    return (1+int(exceedances))/(DRAWS+1)


def holm(pvalues):
    order = np.argsort(pvalues, kind="stable")
    result = np.empty(len(order))
    scaled = np.array(pvalues)[order]*np.arange(len(order),0,-1)
    result[order] = np.minimum(1,np.maximum.accumulate(scaled))
    return result


def primary(stage, table, output):
    fresh = stage=="confirmation"
    n = 150 if fresh else 50
    size = 27 if fresh else 9
    split = SPLIT if fresh else "RULER_50_development"
    manifest = ROOT/"provenance/splits"/NAME/"manifest.json" if fresh else ROOT/"provenance/ruler50_manifest.json"
    manifest_sha = sha(manifest)
    if fresh:
        freeze = json.loads(manifest.read_text())
    dev_prov = {r["run_id"]:r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_text())["runs"]}
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    with table.open() as f:
        entries = list(csv.reader(f,delimiter="\t"))
    configs = []
    coverage = defaultdict(set)
    for idx,task,path in entries:
        cfg = json.loads(Path(path).read_text())
        arm, = cfg["arms"]
        if (task,arm) not in ARMS:
            continue
        reg = registry[cfg["run_id"]]
        assert cfg["task"]==task and cfg["array_index"]==int(idx)
        assert cfg["split"]==reg["split"]==split and reg["manifest_sha256"]==cfg["manifest_sha256"]==manifest_sha
        assert cfg["protocol"]=="unified_replay" and cfg["length"]==131072 and cfg["n"]==50
        assert cfg["code_revision"]==reg["code_revision"] and sha(path)==reg["config_sha256"]
        if reg["status"]!="official_scored":
            raise ValueError(f"Outcomes remain sealed: {cfg['run_id']} is {reg['status']}")
        pos = cfg["item_positions"]
        assert len(set(pos))==50 and set(pos).isdisjoint(coverage[task,arm])
        coverage[task,arm].update(pos)
        if fresh:
            panel = freeze["panels"][task]
            assert cfg["data_sha256"]==panel["data_sha256"]
            for p in pos:
                ident = panel["rows"][p]
                assert ident["subset_position"]==p and cfg["input_identities"][str(p)]==[ident["source_index"],ident["input_sha256"]]
        configs.append((cfg,reg))
    if len(configs)!=size or set(coverage)!=ARMS or any(s!=set(range(n)) for s in coverage.values()):
        raise ValueError("Incomplete primary panel. All outcomes remain sealed.")
    # The complete roster/status gate precedes the first read of any outcome.
    groups = defaultdict(dict)
    provenance = []
    for cfg,reg in configs:
        run = Path(cfg["output"])
        retains = dict(line.split(maxsplit=1)[::-1] for line in (run/"retained.sha256").read_text().splitlines())
        for rel in ("items.jsonl","decoded_labels.jsonl.gz","official/item_scores.csv"):
            assert sha(run/rel) == retains[rel]
        rows, meta = read_run(cfg,reg)
        if not fresh:
            assert meta==dev_prov[cfg["run_id"]]
        provenance.append(meta)
        for r in rows:
            groups[r["task"],r["arm"]][r["subset_position"]] = r
    results = []
    for exp,task,a,b in PRIMARY:
        left,right = groups[task,a],groups[task,b]
        binary = task!="niah_multivalue"
        stat = paired(left,right,binary)
        p = stat.pop("mcnemar_exact_p")
        if not binary:
            p = sign_permutation(np.array([left[i]["official_score"]-right[i]["official_score"] for i in range(n)]))
        results.append(dict(stage=stage,experiment=exp,task=task,length=131072,left=a,right=b,**stat,
                            test="exact McNemar" if binary else "paired sign permutation",p=p))
    for row,adjusted in zip(results,holm([r["p"] for r in results]),strict=True):
        row["p_holm"] = adjusted
    output.mkdir(parents=True,exist_ok=False)
    write_table(output/"primary.csv",results)
    (output/"provenance.json").write_text(json.dumps(dict(stage=stage,split=split,manifest=manifest_sha,
                                                           runs=provenance),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=["development","confirmation"],required=True)
    p.add_argument("--table",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    primary(a.stage,a.table,a.output)
