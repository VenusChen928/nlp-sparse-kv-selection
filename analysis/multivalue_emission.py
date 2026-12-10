"""Align saved development page-visibility traces to the first emitted digit of each target."""
import argparse
import json
from os.path import commonprefix
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

from development_error_details import loaded
from matched_development import ROOT, write_table

TASK="niah_multivalue"


def event_steps(row,values,tok):
    ids=row["tokens"]
    raw=tok.decode(ids,skip_special_tokens=True)
    assert raw==row["pred"] and len(ids)==len(row["steps"])
    offsets=[len(commonprefix([raw,tok.decode(ids[:i+1],skip_special_tokens=True)])) for i in range(len(ids))]
    assert offsets==sorted(offsets) and offsets[-1]==len(raw)
    steps=[]
    for value in values:
        start=raw.find(value)
        if start<0:
            steps.append(None)
            continue
        step=next(t for t,stop in enumerate(offsets) if stop>start)
        assert (not step or offsets[step-1]<=start) and offsets[step]>start
        steps.append(step)
    return steps


def at(row,i,step,static):
    if step is None or not 0<=step<len(row["steps"]):
        return None
    measure=row["steps"][0 if static else step]["visibility"]["per_span_full"]
    assert len(measure)==4
    return 100*measure[i]


def analyze(root,out):
    prov={r["run_id"]:r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"]}
    dynamic,dl,_,dp,ds=loaded(TASK,"quest8",root,prov)
    frozen,fl,_,fp,fs=loaded(TASK,"quest_frozen",root,prov)
    cfg=json.loads((root/"dev-matched-20261209a-niah_multivalue-quest8/config.json").read_bytes())
    tok=AutoTokenizer.from_pretrained(cfg["model_root"],local_files_only=True)
    rows=[]
    for p in range(50):
        d,f=dynamic[p],frozen[p]
        assert d["input_sha256"]==f["input_sha256"] and d["prompt_sha256"]==f["prompt_sha256"]
        assert dl[p]["targets"]==fl[p]["targets"]
        assert d["steps"][0]["selection_sha256"]==f["steps"][0]["selection_sha256"]
        assert len(d["steps"])==sum("visibility" in s for s in d["steps"])
        assert sum("visibility" in s for s in f["steps"])==1
        values=[s["expected"] for s in dl[p]["targets"]]
        assert len(set(values))==4
        de,fe=event_steps(d,values,tok),event_steps(f,values,tok)
        for predicted,score,steps in ((dp[p],ds[p],de),(fp[p],fs[p],fe)):
            assert [v in predicted for v in values]==[s is not None for s in steps]
            assert score==25*sum(s is not None for s in steps)
        for i,v in enumerate(values):
            a,b=de[i],fe[i]
            assert a is not None
            rec=dict(task=TASK,length=131072,subset_position=p,source_index=d["index"],input_sha256=d["input_sha256"],
                     target=v,target_span_index=i,dynamic_first_token_step=a,frozen_first_token_step=b,
                     dynamic_steps=len(d["steps"]),frozen_steps=len(f["steps"]))
            for lag,tag in ((0,"at"),(-1,"before")):
                rec["dynamic_"+tag]=at(d,i,a+lag,False)
                rec["frozen_"+tag]=at(f,i,b+lag if b is not None else None,True)
                rec["frozen_"+tag+"_dynamic_step"]=at(f,i,a+lag,True)
            rows.append(rec)
    summaries=[]
    def describe(cohort,values,metric,observations):
        array=np.array([v for v in observations if v is not None])
        q=np.percentile(array,[25,50,75]) if len(array) else [None]*3
        summaries.append(dict(cohort=cohort,target_values=len(values),metric=metric,n=len(array),
                              unavailable=len(values)-len(array),q1_pct=q[0],median_pct=q[1],q3_pct=q[2],
                              mean_pct=float(np.mean(array)) if len(array) else None))
    for cohort in ("all","both emitted","Frozen missed"):
        cases=[r for r in rows if cohort=="all" or (r["frozen_first_token_step"] is None)==(cohort=="Frozen missed")]
        for when in ("before","at"):
            for field in ("dynamic_"+when,"frozen_"+when,"frozen_"+when+"_dynamic_step"):
                if field=="frozen_"+when and cohort=="Frozen missed":
                    continue
                describe(cohort,cases,field,[r[field] for r in cases])
            for comparison,control in (("own","frozen_"+when),("dynamic_clock","frozen_"+when+"_dynamic_step")):
                if comparison=="own" and cohort!="both emitted":
                    continue
                describe(cohort,cases,"dynamic_minus_frozen_"+comparison+"_"+when,
                         [r["dynamic_"+when]-r[control] if r[control] is not None and r["dynamic_"+when] is not None else None for r in cases])
    out.mkdir(parents=True,exist_ok=False)
    write_table(out/"events.csv",rows)
    write_table(out/"summary.csv",summaries)
    (out/"provenance.json").write_text(json.dumps(dict(split=cfg["split"],protocol=cfg["protocol"],step_origin=0,
        runs=[prov["dev-matched-20261209a-niah_multivalue-"+a] for a in ("quest8","quest_frozen")]),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    analyze(a.runs,a.output)
