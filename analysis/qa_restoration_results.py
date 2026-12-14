"""Report exploratory QA restoration and the historical oracle on the same 50 items."""
import argparse
import csv
import json
from pathlib import Path

from matched_development import ROOT, paired, read_run, sha, write_table


def summarize(table,oracle_items,output):
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        reg={r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    with table.open() as f:
        tasks=list(csv.reader(f,delimiter="\t"))
    assert sorted(int(x[0]) for x in tasks)==list(range(29))
    cfgs=[json.loads(Path(path).read_bytes()) for _,_,path in tasks]
    for cfg in cfgs:
        if reg[cfg["run_id"]]["status"]!="official_scored":
            raise ValueError("Campaign incomplete. Keep follow-up results sealed.")
    anchor=ROOT/"artifacts/dev-matched-20261209a-qa_1-snap_correct/config.json"
    groups={}
    meta=[]
    for config in [anchor,*(Path(cfg["output"])/"config.json" for cfg in cfgs[-2:])]:
        c=json.loads(config.read_bytes())
        run=reg[c["run_id"]]
        assert run["config_sha256"]==sha(config) and run["manifest_sha256"]==c["manifest_sha256"]==sha(ROOT/"provenance/ruler50_manifest.json")
        assert (run["split"],c["task"],c["length"])==("RULER_50_development","qa_1",131072)
        rows,provenance=read_run(c,run)
        arm,=c["arms"]
        meta.append(provenance)
        groups[arm]={r["subset_position"]:r for r in rows}
    original=groups["snap_correct"]
    with oracle_items.open() as f:
        oracle=[r for r in csv.DictReader(f) if r["task"]=="qa_1" and int(r["length"])==131072]
    assert len(oracle)==50
    for r in oracle:
        p=int(r["subset_position"])
        assert r["input_sha256"]==original[p]["input_sha256"]
    arms=[]
    for arm,bypos in groups.items():
        assert set(bypos)==set(range(50))
        v=list(bypos.values())
        arms.append(dict(arm=arm,n=50,score=sum(r["official_score"] for r in v)/50,
                         all_heads_full=sum(r["first_full"]==1 for r in v),
                         full_and_wrong=sum(r["first_full"]==1 and r["official_score"]==0 for r in v)))
    arms.append(dict(arm="historical_gold_inplace_mask",n=50,score=sum(float(r["oracle_score"]) for r in oracle)/50,
                     all_heads_full="",full_and_wrong=""))
    comparisons=[]
    for left,right in (("snap_gold","snap_random"),("snap_gold","snap_correct"),("snap_random","snap_correct")):
        comparisons.append(dict(left=left,right=right,**paired(groups[left],groups[right],True)))
    output.mkdir(parents=True,exist_ok=False)
    write_table(output/"arms.csv",arms)
    write_table(output/"paired.csv",comparisons)
    (output/"provenance.json").write_text(json.dumps(dict(runs=meta,oracle_items_sha256=sha(oracle_items)),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("table","oracle-items","output"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    summarize(a.table,a.oracle_items,a.output)
