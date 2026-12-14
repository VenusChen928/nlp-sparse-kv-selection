"""Read the nine post hoc development cells after all nine reach official scoring."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np

from classify_native_failures import classify as classify_qa, evidence
from e5_needle_results import classify as classify_uuid
from matched_development import ROOT, paired, sha, write_table

TASKS=("niah_single_3","niah_multikey_2","niah_multikey_3","niah_multivalue","qa_1")
ARMS=("snap_correct","quest_frozen","quest8")
X1=[(t,"quest_frozen") for t in TASKS[:3]]
X2=[(t,a) for t in ("qa_1",TASKS[2]) for a in ("snap_g_only","snap_g_random")]
X3=[(t,"snap_dense01") for t in TASKS[:2]]
NEW=X1+X2+X3
OLD_QA="dev-e5qa-20261210a-qa_1-snap_gold-s0"
OLD_MK="dev-e5needle-20261210a-niah_multikey_3-snap_gold_needle"


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def rid_for(t,a):
    if a=="g_snap":
        return OLD_QA if t=="qa_1" else OLD_MK
    prefix="dev-posthoc-20261211-" if (t,a) in NEW or a in ("snap_gold_prefix", "snap_correct_prefix") else "dev-matched-20261209a-"
    return prefix+t+"-"+a


def load_run(root,t,a,registry,geometry):
    rid=rid_for(t,a)
    folder=root/rid
    c=json.loads((folder/"config.json").read_bytes())
    reg=registry[rid]
    assert c["task"]==t and c["run_id"]==rid and c["split"]==reg["split"]=="RULER_50_development"
    assert c["length"]==131072 and c["n"]==50 and reg["status"]=="official_scored"
    assert sha(folder/"config.json")==reg["config_sha256"] and c["code_revision"]==reg["code_revision"]
    retained={s.split(maxsplit=1)[1]:s.split()[0] for s in (folder/"retained.sha256").read_text().splitlines()}
    for file in ("items.jsonl","official/item_scores.csv","official/submission.csv"):
        assert sha(folder/file)==retained[file]
    score={int(r["subset_position"]):float(r["official_item_score"]) for r in read_csv(folder/"official/item_scores.csv")}
    pred={int(r["ID"].split("/")[-2]):r["Prediction"] for r in read_csv(folder/"official/submission.csv")}
    assert set(score)==set(pred)==set(range(50))
    cases={}
    with (folder/"items.jsonl").open() as f:
        for r in map(json.loads,f):
            p=r["pos"]
            assert p not in cases and c["input_identities"][str(p)]==[r["index"],r["input_sha256"]]
            assert r["task"]==t and c["arms"]==[r["arm"]]
            v=[s["visibility"]["full"] for s in r["steps"] if "visibility" in s]
            assert len(v)==(len(r["tokens"]) if a=="quest8" else 1)
            dense=2 if a in ("quest8","quest_frozen","snap_dense01") else 0
            assert r["steps"][0]["sparse_layers"]==36-dense
            item=dict(source_index=r["index"],input_sha256=r["input_sha256"],prompt_sha256=r["prompt_sha256"],
                      official_score=score[p],first=v[0],across=float(np.mean(v)),dense=dense,
                      prediction=pred[p],selection_hash=r["steps"][0]["selection_sha256"],first_token=r["tokens"][0],
                      raw_prediction=r["pred"])
            if a in ("snap_gold_prefix", "snap_correct_prefix"):
                item["prefix_audit"] = r["posthoc"]
            if a in ("snap_g_only","snap_g_random","g_snap"):
                row=geometry[t][p]
                assert row["prompt_sha256"]==r["prompt_sha256"]
                assert row["gold_count"]>0
                width=r["steps"][0]["prompt_per_layer_head"]
                if a=="g_snap":
                    assert item["selection_hash"]==row["snap_selection_sha256"] and width==row["snap_width"]
                    # Both G+Snap masks were verified complete on the requested unit in the earlier audits.
                    assert v[0]==1
                    item["first"]=item["across"]=1.0
                else:
                    detail=r["posthoc"]
                    assert detail["other_prompt_tokens"]==width-row["gold_count"] and detail["prefix_full"]==detail["gold_full"]==1
                    item["first"]=item["across"]=detail["gold_full"]
                    if "qa_reference" in detail:
                        item["qa_reference"]=detail["qa_reference"]
                item.update(gold_tokens=row["gold_count"],other_tokens=width-row["gold_count"])
            cases[p]=item
    assert set(cases)==set(range(50))
    return cases,dict(run_id=rid,task=t,arm=a,config_sha256=reg["config_sha256"],revision=c["code_revision"],
                      input_sha256=c["data_sha256"],manifest_sha256=c["manifest_sha256"],job_id=reg["job_id"],
                      item_scores_sha256=retained["official/item_scores.csv"],trace_sha256=retained["items.jsonl"])


def analyze(root, out):
    with (ROOT/"provenance/runs/registry.tsv").open() as f:
        registry={r["run_id"]:r for r in csv.DictReader(f,delimiter="\t")}
    if any(registry.get(rid_for(t,a),{}).get("status")!="official_scored" for t,a in NEW):
        raise ValueError("The nine post hoc elements have not all completed official scoring.")
    geom=ROOT/"results/posthoc/x2-geometry.json"
    geometry=json.loads(geom.read_bytes())
    groups,prov={},[]
    def load(t,a):
        if (t,a) not in groups:
            groups[t,a],pr=load_run(root,t,a,registry,geometry)
            prov.append(pr)
        return groups[t,a]
    def mean(cases,k):
        return float(np.mean([x[k] for x in cases.values()]))
    def estimate(t,a):
        g=load(t,a)
        dense=g[0]["dense"]
        f,ac=mean(g,"first"),mean(g,"across")
        return dict(score=mean(g,"official_score"),first_full_sparse_pct=100*f,step_mean_full_sparse_pct=100*ac,
                    first_full_all_pct=100*(dense+(36-dense)*f)/36,step_mean_full_all_pct=100*(dense+(36-dense)*ac)/36,
                    mean_non_gold_prompt_tokens=mean(g,"other_tokens") if "other_tokens" in g[0] else "")
    comparisons=[]
    for t,a in X1+X3+X2:
        controls=(("quest8","snap_correct") if (t,a) not in X2 else
                  (("snap_g_random","g_snap") if a=="snap_g_only" else ("g_snap",)))
        for b in controls:
            left,right=load(t,a),load(t,b)
            if (t,a) in X1 and b=="quest8":
                assert all((r["selection_hash"],r["first_token"])==(right[p]["selection_hash"],right[p]["first_token"]) for p,r in left.items())
            stat=paired(left,right,True)
            comparisons.append(dict(task=t,length=131072,arm=a,reference=b,**stat,**estimate(t,a)))
    matrix=[dict(task=t,**{a:mean(load(t,a),"official_score") for a in ARMS}) for t in TASKS]
    context=[]
    errors=[]
    for t in ("qa_1",TASKS[2]):
        c=json.loads((root/rid_for(t,"g_snap")/"config.json").read_bytes())
        data=Path(c["data_root"])/t/"131072.jsonl"
        assert sha(data)==c["data_sha256"]
        with data.open() as f: source=list(map(json.loads,f))
        for a in ("snap_g_only","snap_g_random","g_snap"):
            g=load(t,a)
            context.append(dict(task=t,arm=a,**estimate(t,a)))
            for p,r in g.items():
                if r["official_score"]==100: continue
                src=source[p]; ev=evidence(t,src)
                label=(classify_qa(t,r["prediction"],src["outputs"],ev)[1] if t=="qa_1" else
                       classify_uuid(r["prediction"],src["outputs"][0],ev["donors"]))
                errors.append(dict(task=t,length=131072,arm=a,subset_position=p,category=label))
    audit=[]
    for p,r in load("qa_1","snap_g_random").items():
        audit.append(dict(subset_position=p,**r["qa_reference"]))
    verified=[r for r in audit if r["historical_hash_equal"]]
    qa_prefix=dict(verified_items=len(verified),total_items=len(audit))
    if verified:
        heads=len(verified)*36*32
        tokens=sum(geometry["qa_1"][r["subset_position"]]["prefix_end"]*36*32 for r in verified)
        qa_prefix.update(token_head_pct=100*sum(r["prefix_hits"] for r in verified)/tokens,
                         entire_prefix_head_pct=100*sum(r["prefix_full_heads"] for r in verified)/heads,
                         sink_head_pct=100*sum(r["sink_heads"] for r in verified)/heads)
    oracle_path=ROOT/"results/gold_evidence/paired-audit/mask-items.csv"
    oracle=[r for r in read_csv(oracle_path) if r["task"]=="qa_1" and int(r["length"])==131072]
    qa=load("qa_1","snap_g_only")
    assert len(oracle)==50 and len({r["subset_position"] for r in oracle})==50
    for r in oracle: assert qa[int(r["subset_position"])]["input_sha256"]==r["input_sha256"]
    out.mkdir(parents=True,exist_ok=False)
    for name,rows in (("paired",comparisons),("static-versus-refresh",matrix),("gold-context",context),
                      ("error-items",errors),("qa-historical-prefix",audit)):
        write_table(out/(name+".csv"),rows)
    counts=Counter((r["task"],r["arm"],r["category"]) for r in errors)
    write_table(out/"error-counts.csv",[dict(task=t,arm=a,category=k,count=n) for (t,a,k),n in sorted(counts.items())])
    (out/"provenance.json").write_text(json.dumps(dict(split="RULER_50_development",post_hoc_exploratory=True,
        geometry_sha256=sha(geom),qa_oracle_sha256=sha(oracle_path),qa_oracle_score=float(np.mean([float(r["oracle_score"]) for r in oracle])),
        qa_g_only_score=mean(qa,"official_score"),qa_gsnap_prefix_among_verified=qa_prefix,runs=prov),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--runs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    analyze(a.runs.resolve(),a.output)
