"""Rebuild paper exhibit values from scored items, report bindings and certified results."""
import argparse
import csv
import hashlib
import json
import math
import runpy
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/"analysis")]
from report_inputs import DEV, CONF, Inputs, name
from experiments.evidence_edits.composition.ledger import measurements

TASKS = ["single-3","multikey-2","multikey-3","multivalue","qa_1","cwe"]
METHODS = ["FullKV","Random KV Drop","StreamingLLM postprefill","SnapKV","Quest p8","Quest p16"]
FIELDS = "id meaning value n dataset protocol unit source_file source_commit asset".split()


def read(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields=None):
    with Path(path).open("w",newline="") as f:
        w=csv.DictWriter(f,fields or list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def wilson(v,n):
    p=v/100
    z=1.96
    den=1+z*z/n
    c=(p+z*z/(2*n))/den
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return (0 if v==0 else 100*(c-h), 100 if v==100 else 100*(c+h))


def boot(x):
    x=np.asarray(x,float)
    rng=np.random.default_rng(42)
    return np.quantile(x[rng.integers(len(x),size=(10000,len(x)))].mean(axis=1),[.025,.975])


@lru_cache(None)
def revision(source):
    return subprocess.check_output(["git","-C",str(ROOT),"log","-1","--format=%H","--",source],text=True).strip()


class Data:
    def __init__(self,repo,runs):
        self.repo=repo
        self.inputs=Inputs(runs)
        self.data=repo/"exhibits/data"
        self.ledger={r["id"]:r for r in read(repo/"exhibits/numbers.csv") if r["id"].startswith("M")}
        self.fig={(r["asset"],r["panel"],r["category"],r["series"]):r["id"] for r in read(self.data/"figure-data.csv")}
        self.bind={(r["asset"],int(r["row"]),r["column"]):r["id"] for r in read(self.data/"table-bindings.csv")}
        self.extra={}
        self.points=[]

    def table(self,asset,match,col):
        key, = [i for i,r in enumerate(read(self.data/(asset+".csv")),1) if all(r[k]==v for k,v in match.items())]
        return self.bind[asset,key,col]

    def emit(self,fig,panel,row,series,role,value,source,n=50,split=DEV,protocol="matched replay",unit="",ident=None):
        key=" | ".join([fig,panel,row,series,role])
        if ident is None:
            ident="P"+hashlib.sha256(key.encode()).hexdigest()[:12]
            revs=[]
            for path in source.split("|"):
                if path.startswith("artifacts/"):
                    revs.append(self.inputs.registry[Path(path).parts[1]]["code_revision"])
                else:
                    revs.append(revision(path))
            assert all(revs),source
            self.extra[ident]=dict(id=ident,meaning=key,value=value,n=n,dataset=split,protocol=protocol,
                                   unit=unit or role,source_file=source,source_commit="|".join(dict.fromkeys(revs)),asset=fig)
        else:
            assert float((self.ledger.get(ident) or self.extra[ident])["value"]) == float(value),(key,ident,value)
        self.points.append(dict(figure=fig,panel=panel,row=row,series=series,role=role,value=value,id=ident))
        return value

    def point(self,fig,panel,row,series,val,source,*,n=50,split=DEV,protocol="matched replay",interval=None,ids=(),unit="RULER points"):
        vals=[val] if interval is None else [val,*interval]
        for i,(role,v) in enumerate(zip(("value","low","high"),vals)):
            self.emit(fig,panel,row,series,role,v,source,n,split,protocol,unit,ids[i] if i<len(ids) else None)

    def linked(self,fig,panel,row,series,ident,kind=None,**kw):
        src=self.ledger[ident]
        v=float(src["value"])
        n=int(kw.pop("n",src["n"]))
        self.point(fig,panel,row,series,v,kw.pop("source",src["source_file"]),n=n,split=src["dataset"],
                   protocol=src["protocol"],interval=wilson(v,n) if isinstance(kind,str) and kind=="binary" else kind,ids=[ident],**kw)


def native(d):
    # Apply the pinned official metric to each retained, already postprocessed prediction.
    base=d.repo/"baselines/RULER/data/official/tools/nvidia_ruler_main_38da79d/scripts"
    metrics=runpy.run_path(str(base/"eval/synthetic/constants.py"))["TASKS"]
    specs=yaml.safe_load((base/"synthetic.yaml").read_text())
    predictions=d.repo/"results/ruler_baselines/predictions"
    groups={}
    for path in sorted(predictions.glob("*.csv")):
        task=path.stem
        metric=metrics[specs[task]["task"]]["metric_fn"]
        rows=read(path)
        for length in sorted({int(r["context_length"]) for r in rows}):
            block=[r for r in rows if int(r["context_length"])==length]
            assert len(block)==50
            refs=[json.loads(r["references_json"]) for r in block]
            for method in METHODS:
                x=[metric([r[method]],[ref]) for ref,r in zip(refs,block)]
                groups[task,length,method]=(np.array(x),metric([r[method] for r in block],refs))
    for r in read(d.repo/"results/ruler_baselines/scores_by_task_length.csv"):
        key=r["task"],int(r["context_length"]),r["method"]
        assert groups[key][1]==float(r["ruler_score"])
    for method in METHODS:
        for length in sorted({key[1] for key in groups}):
            rng=np.random.default_rng(42)
            draws=[]
            for (t,l,m),(x,_) in sorted(groups.items()):
                if (l,m)==(length,method):
                    draws.append(x[rng.integers(50,size=(10000,50))].mean(axis=1))
            assert len(draws)==13
            label=f"{length//1024}K"
            d.linked("native","macro",label,method,d.fig["F1","Length profile",label,method],
                     np.quantile(np.mean(draws,axis=0),[.025,.975]),source="|".join(str(p.relative_to(d.repo)) for p in sorted(predictions.glob("*.csv"))))
        for t in TASKS:
            raw="niah_"+t.replace("-","_") if t not in ("qa_1","cwe") else t
            x,_=groups[raw,131072,method]
            ident=d.fig["F1","128K task grid",t,method]
            d.linked("native","tasks",t,method,ident,boot(x) if t in ("multivalue","cwe") else "binary",
                     source=str((predictions/(raw+".csv")).relative_to(d.repo)))

    # Preserve ledger bindings for the full native reproduction.
    d.points=[r for r in d.points if r["panel"]!="tasks" or r["series"] not in METHODS[1:3]]


def primary_signal(d):
    for r in read(d.data/"T-primary.csv")[:5]:
        k=r["Contrast"].split()[0]
        for s,split in (("D",DEV),("C",CONF)):
            cols=[s+" "+c for c in ("Δ","Low","High")]
            ids=[d.table("T-primary",{"Contrast":r["Contrast"]},col) for col in cols]
            d.point("primary_effects","effect",k,s,float(r[cols[0]]),d.ledger[ids[0]]["source_file"],
                    n=int(r[s+" n"]),split=split,interval=[float(r[c]) for c in cols[1:]],ids=ids)
            if s=="C":
                for c in ("W","L","T"):
                    d.linked("primary_effects","counts",k,c,d.table("T-primary",{"Contrast":r["Contrast"]},"C "+c))
    for arm in ("Correct","Blind","Mismatched"):
        for split in ("Dev","Conf"):
            d.linked("rq1_signal","score",arm,split,d.fig["F2","Multikey-2 score",arm,split],"binary")
        for c in ("Assigned donor","Other needle","Absent number","No full number"):
            d.linked("rq1_signal","errors",arm,c,d.fig["F2","Error composition","Conf "+arm,c])
    source="results/matched_development/paired.csv"
    for r in read(d.repo/source):
        if r["experiment"]=="E1" and r["right"]=="snap_blind":
            d.point("rq1_signal","effects",r["task"],"Dev",float(r["delta_points"]),source,
                    interval=[float(r[c]) for c in ("ci95_low","ci95_high")])
    first=read(d.data/"T-primary.csv")[0]
    ids=[d.table("T-primary",{"Contrast":first["Contrast"]},c) for c in ("C Δ","C Low","C High")]
    vals=[float(d.ledger[k]["value"]) for k in ids]
    d.point("rq1_signal","effects","niah_multikey_2","Conf",vals[0],d.ledger[ids[0]]["source_file"],
            n=150,split=CONF,interval=vals[1:],ids=ids)


def rq2(d):
    for t in TASKS[:5]:
        raw=t if t=="qa_1" else "niah_"+t.replace("-","_")
        for arm,label in (("snap_correct","Snap Correct"),("quest_frozen","Quest frozen"),("quest8","Quest dynamic")):
            ident=d.fig["F3","Selection frequency",t,label]
            if t=="multivalue" or t=="single-3":
                items=list(d.inputs.items(raw,arm).values())
            d.linked("rq2_timing","score",t,label,ident,boot([v["official_score"] for v in items]) if t=="multivalue" else "binary")
            if t=="single-3":
                for clock,fn in (("First",lambda x:x[0]),("Across",np.mean)):
                    x=[100*fn(v["full"]) for v in items]
                    d.linked("rq2_timing","visibility",label,clock,d.fig["F3","single-3 visibility",label,clock],boot(x))
        if t in TASKS[:2]:
            source="results/posthoc/paired.csv"
            r,=[r for r in read(d.repo/source) if (r["task"],r["arm"],r["reference"])==(raw,"snap_dense01","snap_correct")]
            v=float(r["left_mean"])
            d.point("rq2_timing","score",t,"Snap dense",v,source,interval=wilson(v,50))
    source="results/matched_development/multivalue-emission/summary.csv"
    for grp,metric,label in (("all","dynamic_at","Per-step"),("both emitted","frozen_at","Frozen · both emitted"),
                             ("Frozen missed","frozen_at_dynamic_step","Frozen · missed")):
        r,=[r for r in read(d.repo/source) if (r["cohort"],r["metric"])==(grp,metric)]
        d.point("rq2_timing","emission",label,"IQR",float(r["median_pct"]),source,n=int(r["n"]),
                interval=[float(r["q1_pct"]),float(r["q3_pct"])],unit="percent of sparse heads")
        d.emit("rq2_timing","emission",label,"IQR","n",int(r["n"]),source,n=int(r["n"]),unit="values")
    for cell in ("multikey-3 / dev","multikey-3 / conf","single-3 / dev"):
        for page in ("p8","p16"):
            d.linked("rq2_unit","score",cell,page,d.fig["F4","Official score",cell,page],"binary")
            if cell.startswith("single"): continue
            split=CONF if cell.endswith("conf") else DEV
            arm="quest"+page[1:]
            raw="niah_multikey_3"
            paths=[d.inputs.raw(rid,"items.jsonl") for rid in name(raw,arm,split)]
            first,across=[],[]
            for path in paths:
                with path.open() as stream:
                    for r in map(json.loads,stream):
                        fractions=[s["visibility"]["distractor_fraction_of_visible_prompt"] for s in r["steps"] if "visibility" in s]
                        first.append(fractions[0]*100)
                        across.append(np.mean(fractions)*100)
            src="|".join(str(p.relative_to(d.repo)) for p in paths)
            d.point("rq2_unit","First",cell,page,np.mean(first),src,n=len(first),split=split,interval=boot(first),unit="percent of visible slots")
            d.linked("rq2_unit","Across",cell,page,d.fig["F4","Distractor exposure",cell,page],boot(across))


def rq3(d):
    fig="rq3_evidence"
    for task in ("multikey-3","qa_1"):
        for col in ("Original","Snap + Gold (corrected)","Gold + Random","Gold only","Snap + Gold + prefix"):
            d.linked(fig,"score",task,col,d.table("T-RQ3",{"Task":task},col),"binary")
    for split in ("development","confirmation"):
        for col in ("Gold","Random"):
            d.linked(fig,"score","multikey-3",col+" "+split,d.table("A-E5-versions",{"Split":split,"Evicted ranks":"Corrected · lowest"},col),"binary")
    for arm,src,field in (("FullKV","results/matched_development/arms.csv","official_score"),
                          ("Oracle","results/gold_evidence/paired-audit/paired-counts.csv","mean_score")):
        r,=[r for r in read(d.repo/src) if r["task"]=="qa_1" and (r.get("arm")=="all_visible" or (r.get("length"),r.get("method"))==("131072","gold_inplace_mask"))]
        val=float(r[field])
        d.point(fig,"score","qa_1",arm,val,src,interval=wilson(val,50),protocol="oracle in-place" if arm=="Oracle" else "matched replay")
    src="results/gold_evidence/correction/diagnostics/error-counts.csv"
    errs={r["category"]:int(r["count"]) for r in read(d.repo/src) if (r["split"],r["task"],r["arm"])==("RULER_fixed150_confirmation","niah_multikey_3","snap_gold")}
    for c,raw in (("Repetition","repeated output"),("True prefix","true value prefix"),("Other","other")):
        d.point(fig,"errors","Gold value (conf.)",c,errs.get(raw,0),src,n=150,split=CONF,unit="items")
        for arm in ("Snap + Gold (corrected)","Gold only","Gold + Random"):
            d.linked(fig,"errors",arm,c,d.fig["F5","multikey-3 errors",arm,c])
    counts=[r for r in d.points if r["figure"]==fig and r["panel"]=="errors"]
    for arm in dict.fromkeys(r["row"] for r in counts):
        forms=[r for r in counts if r["row"]==arm]
        total=sum(int(r["value"]) for r in forms)
        split=CONF if arm=="Gold value (conf.)" else DEV
        source=src if split==CONF else "exhibits/data/figure-data.csv"
        d.emit(fig,"error shares",arm,"wrong answers","n",total,source,n=total,split=split,unit="items")
        for r in forms:
            d.point(fig,"error shares",arm,r["series"],100*r["value"]/total,source,
                    n=total,split=split,unit="percent of wrong answers")
    # Keep historical count and interval IDs in the ledger. Export only rendered fields.
    d.points=[r for r in d.points if r["figure"]!=fig or
              (r["panel"]!="errors" and r["series"]!="Snap + Gold + prefix")]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, help="Retained run root for rebuilding the historical registry")
    for k in ("repo","out"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.runs is None:
        from panel_values import FIELDS as PANEL_FIELDS, prepare
        points, extra = prepare(a.repo.resolve())
        a.out.mkdir(parents=True, exist_ok=True)
        write(a.out/"figure-values.csv", points, PANEL_FIELDS)
        write(a.out/"panel-numbers.csv", extra, FIELDS)
        return
    d=Data(a.repo.resolve(),a.runs.resolve())
    for r in measurements(d.repo):
        r["source_commit"]=revision(r["source_file"])
        d.extra[r["id"]]=r
    primary_row=read(d.data/"T-primary.csv")[0]
    for figure in ("primary_effects","rq1_signal","rq2_unit","rq3_evidence"):
        for split in ("D","C"):
            ident=d.table("T-primary",{"Contrast":primary_row["Contrast"]},split+" n")
            d.linked(figure,"sample","split",split,ident)
            if figure=="rq1_signal" and split=="D":
                d.linked("rq2_timing","sample","split",split,ident)
    native(d)
    primary_signal(d)
    rq2(d)
    rq3(d)
    a.out.mkdir(parents=True,exist_ok=True)
    write(a.out/"figure-values.csv",d.points)
    write(a.out/"numbers.csv",list(d.extra.values()),FIELDS)


if __name__=="__main__":
    main()
