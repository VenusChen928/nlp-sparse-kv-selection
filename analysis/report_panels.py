"""Numerical panels, official pairings and representative-case selection."""
from collections import Counter
import gzip
import json

import numpy as np

from classify_native_failures import evidence, NUMBER
from matched_development import paired
from report_inputs import DEV, CONF, REPLAY, NATIVE, SINGLE, MK, RESTORED, FINAL_PREFIX, CORRECTION, name, dumpcsv
from report_book import result, rel

M2="niah_multikey_2"
MV="niah_multivalue"
ARMS=["snap_correct", RESTORED, "snap_g_random", "snap_g_only"]
RQ3_ARMS=[*ARMS, FINAL_PREFIX]
LABELS={"snap_correct":"Original",RESTORED:"Snap + Gold (corrected)","snap_g_only":"Gold only",
        FINAL_PREFIX:"Snap + Gold + prefix",
        "snap_g_random":"Gold + Random","quest8":"Quest dynamic","quest_frozen":"Quest frozen",
        "quest16":"Quest p16","snap_blind":"Blind","snap_mismatched":"Mismatched","all_visible":"FullKV"}
LABELS.update({"g_snap":"Legacy Gold + Snap","snap_dense01":"Snap dense 0–1"})
def task(t): return t.removeprefix("niah_").replace("multikey_","multikey-").replace("single_","single-")
def label(a): return LABELS.get(a,a)
def both(*paths): return "|".join(dict.fromkeys(x for path in paths for x in path.split("|")))


def panels(b,inp):
    for path,panel in [("scores_by_length","Length profile"),("scores_by_task_length","128K task grid")]:
        src=f"ruler_baselines/{path}.csv"
        for r in result(src):
            length=int(r["context_length"])
            if path=="scores_by_task_length" and length!=131072: continue
            category=(str(length//1024)+"K") if path=="scores_by_length" else task(r["task"])
            b.point("F1",panel,category,r["method"],float(r.get("ruler_score",r.get("macro_mean_ruler_score"))),
                    int(r["n"]),DEV,NATIVE,rel(src),"official score")
    for split in (DEV,CONF):
        s="Dev" if split==DEV else "Conf"
        donor_arm="snap_mismatched"
        source=inp.evidence(M2,donor_arm,split)
        donor={}
        for rid in name(M2,donor_arm,split):
            with gzip.open(inp.raw(rid,"decoded_labels.jsonl.gz"),"rt") as f:
                for line in f:
                    r=json.loads(line); donor[r["pos"]]=r["donor_values"]
        donors={p:set(evidence(M2,r)["donors"]) for p,r in source.items()}
        labelsrc=inp.origin(M2,donor_arm,split,"decoded_labels.jsonl.gz")
        for a,display in zip(("snap_correct","snap_blind","snap_mismatched"),("Correct","Blind","Mismatched")):
            items=inp.items(M2,a,split)
            scores=[r["official_score"] for r in items.values()]
            n=len(scores)
            src=inp.origin(M2,a,split,"official/item_scores.csv")
            b.point("F2","Multikey-2 score",display,s,np.mean(scores),n,split,REPLAY,src,"official score")
            counts=Counter()
            for p,r in items.items():
                if r["official_score"]==100: continue
                assert inp.items(M2,donor_arm,split)[p]["input_sha256"]==r["input_sha256"]
                text=r["pred"]
                values=set(NUMBER.findall(text))
                typ=("Assigned donor" if any(v in text for v in donor[p]) else
                     "Other needle" if values & donors[p] else "Absent number" if values else "No full number")
                counts[typ]+=1
            for k in ("Assigned donor","Other needle","Absent number","No full number"):
                b.point("F2","Error composition",s+" "+display,k,counts[k],n,split,REPLAY,
                        both(src,labelsrc,inp.origin(M2,a,split,"official/submission.csv"),
                             inp.origin(M2,donor_arm,split,f"official/{M2}.jsonl")),"wrong items")
    arms=result("matched_development/arms.csv")
    for r in arms:
        if r["task"] in ("qa_1","cwe") and r["arm"] in ("snap_correct","snap_blind"):
            b.point("F2","Transfer and contrast",r["task"],"Correct" if r["arm"]=="snap_correct" else "Blind",
                    float(r["official_score"]),50,DEV,REPLAY,rel("matched_development/arms.csv"),"official score")
    for t in (SINGLE,M2,MK,MV,"qa_1"):
        for a in ("snap_correct","quest_frozen","quest8"):
            split=DEV
            g=inp.items(t,a,split); n=len(g)
            arm="Snap Correct" if a=="snap_correct" else label(a)
            b.point("F3","Selection frequency",task(t),arm,np.mean([r["official_score"] for r in g.values()]),n,split,
                    REPLAY,inp.origin(t,a,split,"official/item_scores.csv"),"official score")
            if t in (SINGLE,MV):
                for desc,fn in (("First",lambda v:v[0]),("Across",np.mean)):
                    b.point("F3",task(t)+" visibility",arm,desc,100*np.mean([fn(r["full"]) for r in g.values()]),
                            n,split,REPLAY,inp.origin(t,a,split),"percent of sparse layer/head pairs")
    for t,split,desc in ((MK,DEV,"multikey-3 / dev"),(MK,CONF,"multikey-3 / conf"),(SINGLE,DEV,"single-3 / dev")):
        for a,lbl in (("quest8","p8"),("quest16","p16")):
            g=inp.items(t,a,split)
            for panel,field,factor,file in (("Official score","official_score",1,"official/item_scores.csv"),
                                            ("Distractor exposure","exposure",100,"items.jsonl")):
                b.point("F4",panel,desc,lbl,factor*np.mean([r[field] for r in g.values()]),len(g),split,REPLAY,
                        inp.origin(t,a,split,file),"score" if factor==1 else "percent of visible prompt slots")
    for t in ("qa_1",MK):
        for a in RQ3_ARMS:
            errsrc=(CORRECTION+"diagnostics/error-counts.csv" if a==RESTORED else "posthoc/prefix/error-counts.csv")
            if a == FINAL_PREFIX:
                errsrc = "gold_evidence/final-prefix/error-counts.csv"
            error_arm=("snap_gold_needle" if t==MK else "snap_gold") if a==RESTORED else a
            g=inp.items(t,a); n=len(g)
            b.point("F5","Official score",task(t),label(a),np.mean([r["official_score"] for r in g.values()]),n,DEV,
                    REPLAY,inp.origin(t,a,DEV,"official/item_scores.csv"),"official score")
            cats=Counter()
            for row in result(errsrc):
                if (row["task"],row["arm"])!=(t,error_arm) or row.get("split","RULER_50_development")!="RULER_50_development":continue
                k=row["category"]
                if t=="qa_1":
                    k=("Free text" if k.startswith("free text") else "Phrase in docs" if k.startswith("standalone phrase occurs")
                       else "Absent phrase" if k.startswith("standalone QA") else "Non-answer")
                else: k={"distractor UUID":"Distractor UUID","true value prefix":"True prefix","repeated output":"Repetition","other":"Other"}[k]
                cats[k]+=int(row["count"])
            assert sum(cats.values())==sum(x["official_score"]==0 for x in g.values())
            for k in (("Free text","Phrase in docs","Absent phrase","Non-answer") if t=="qa_1" else
                      ("Distractor UUID","True prefix","Repetition","Other")):
                b.point("F5",task(t)+" errors",label(a),k,cats[k],50,DEV,REPLAY,rel(errsrc),"wrong items")


def pair_tables(b,inp):
    devsrc=CORRECTION+"primary/development/primary.csv"; confsrc=CORRECTION+"primary/confirmation/primary.csv"
    rows=[]
    for i,(d,c) in enumerate(zip(result(devsrc),result(confsrc),strict=True)):
        assert all(d[k]==c[k] for k in ("experiment","task","left","right"))
        contrast=["E1a  Correct − Blind","E1b  Correct − Mismatch","E2  Dynamic − Frozen","E3  p8 − p16","E5*  Gold − Random"][i]
        vals=[contrast,task(d["task"])]
        for r in (d,c):
            vals.extend([int(r["n"]),float(r["delta_points"]),float(r["ci95_low"]),float(r["ci95_high"]),
                         float(r["p"]),float(r["p_holm"]),int(r["wins"]),int(r["losses"]),int(r["ties"])])
        rows.append((vals,"50 dev / 150 conf",DEV+" + "+CONF,REPLAY,both(rel(devsrc),rel(confsrc))))
    historical=["E5 deviation · high ranks",task(MK)]
    originals=["matched_development/primary-frozen.csv","matched_confirmation/primary.csv"]
    for oldsrc in originals:
        r,=(v for v in result(oldsrc) if v["experiment"]=="E5")
        historical.extend([int(r["n"]),*[float(r[k]) for k in ("delta_points","ci95_low","ci95_high","p","p_holm")],
                           *[int(r[k]) for k in ("wins","losses","ties")]])
    rows.append((historical,"50 dev / 150 conf",DEV+" + "+CONF,REPLAY,both(*map(rel,originals))))
    b.table("T-primary","Five prespecified paired contrasts","128K  /  Matched replay  /  Each family corrected separately",
        ["Contrast","Task"]+[prefix+" "+k for prefix in ("D","C") for k in ("n","Δ","Low","High","p","Holm p","W","L","T")],rows,
        "D = development. C = confirmation. Low/high = paired bootstrap 95% interval. E2 uses paired sign permutation. Other tests use exact McNemar. *Corrected E5 evicts the lowest eligible ranks. The last row shows the original five-test family's E5 on the same items.")
    rows=[]
    for t in (SINGLE,M2,MK):
        for other in ("snap_correct","quest8"):
            rows.append(pairrow(inp,"X1",t,"quest_frozen",other))
    for t in ("qa_1",MK):
        for i,a in enumerate(RQ3_ARMS):
            for other in RQ3_ARMS[:i]: rows.append(pairrow(inp,"RQ3",t,a,other))
    b.table("T-exploratory","Exploratory paired comparisons","Post hoc  /  RULER_50 development  /  128K  /  Matched replay  /  n = 50",
            ["Set","Task","Left","Right","Left score","Right score","Δ","W","L","T","Exact p"],rows,
            "Two-sided exact McNemar, unadjusted. RQ3 includes all ten pairs per task. Snap + Gold + prefix and Gold + Random match on full evidence, opening prefix, protected tail and 1,920 prompt tokens per head.")
    rows=[]
    for t in ("qa_1",MK):
        scores=[np.mean([r["official_score"] for r in inp.items(t,a).values()]) for a in RQ3_ARMS]
        source=both(*[inp.origin(t,a,DEV,"official/item_scores.csv") for a in RQ3_ARMS])
        rows.append(([task(t),"Document" if t=="qa_1" else "Whole needle",50,*scores],50,DEV,REPLAY,source))
    b.table("T-RQ3","RQ3   /   evidence and surrounding content","Post hoc  /  development  /  128K matched replay  /  official scores",
            ["Task","Gold unit","n",*[label(a) for a in RQ3_ARMS]],rows,
            "Snap + Gold + prefix restores the complete opening after corrected Gold. Gold + Random and Gold only also include the complete prefix. All ten pairings per task appear in T-exploratory.")


def pairrow(inp,group,t,a,other):
    st=paired(inp.items(t,a),inp.items(t,other),True)
    src=both(*[inp.origin(t,x,DEV,"official/item_scores.csv") for x in (a,other)])
    vals=[group,task(t),label(a),label(other)]+[st[k] for k in ("left_mean","right_mean","delta_points","wins","losses","ties","mcnemar_exact_p")]
    return vals,50,DEV,REPLAY,src


def cases(b,inp):
    allrows=[]
    for ident,t,arms in [("A",SINGLE,["snap_correct","quest_frozen","quest8"]),("B",MK,ARMS),("C","qa_1",["all_visible",*ARMS])]:
        groups=[inp.items(t,a) for a in arms]
        positions=[]
        for p in range(50):
            rr=[g[p] for g in groups]
            assert len({(r["input_sha256"],r["prompt_sha256"],r["source_index"]) for r in rr})==1
            scores=[r["official_score"] for r in rr]
            if ident=="A" and scores==[0,0,100] and np.mean(rr[-1]["full"])>rr[-1]["full"][0]:
                positions.append((-(np.mean(rr[-1]["full"])-rr[-1]["full"][0]),p))
            if ((ident=="B" and scores[1:3]==[0,100]) or
                    (ident=="C" and p==32 and scores[0]==0 and scores[-1]==100)):
                positions.append((max(len(r["raw"]) for r in rr),p))
        _,p=min(positions)
        srcrow=inp.evidence(t,arms[0],DEV)[p]; refs=" | ".join(srcrow["outputs"])
        rows=[]
        for a,g in zip(arms,groups):
            r=g[p]; full=r["full"]
            if ident=="B" and a!="snap_correct": assert all(v==1 for v in full)
            unit="target value" if t==SINGLE or (t==MK and a=="snap_correct") else "gold sentence" if t==MK else "gold document"
            src=both(inp.origin(t,a),inp.origin(t,a,DEV,"official/item_scores.csv"),inp.origin(t,arms[0],DEV,f"official/{t}.jsonl"))
            vals=[label(a),p,r["official_score"],unit,100*full[0],100*np.mean(full),100*max(full),100*full[-1],r["raw"]]
            rows.append((vals,1,DEV,REPLAY,src))
            allrows.append(dict(case=ident,task=t,subset_position=p,arm=a,truth=refs,source_index=r["source_index"],
                raw_generation=r["raw"],official_submission=r["pred"],unit=unit,first_pct=100*full[0],
                across_pct=100*np.mean(full),final_pct=100*full[-1],official_score=r["official_score"]))
            if ident=="A":
                for step,v in enumerate(full):
                    b.point("case-A-steps","Complete target",step,label(a),100*v,1,DEV,REPLAY,inp.origin(t,a),"percent of sparse layer/head pairs")
        b.table("case-"+ident,"Case "+ident+"   /   "+task(t),"Development  /  128K  /  Matched replay  /  n = 1  /  Reference: "+refs,
                ["Arm","Subset pos.","Score","Visibility unit","First %","Across %","Peak %","Final %","Decoded output"],rows,
                {"A":"Illustrative maximum mean-minus-first increase among qualifying Dynamic successes. Coverage can fall again at the final step. Quest uses 34 sparse layers.",
                 "B":"Shortest maximum decoded length among qualifying items. Both restoration arms see the same whole sentence. G+Random forces the full prefix. Corrected Snap + Gold retains the prefix by rank. Original logs target-value coverage only.",
                 "C":"Illustrative item chosen for clearly different answer content. The accepted references describe music or record companies. FullKV sees every document token."}[ident])
    dumpcsv(b.data/"cases-verbatim.csv",allrows)
