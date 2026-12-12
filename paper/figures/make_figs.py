"""Render final-size paper exhibits and export the exact inputs consumed by each artist."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import style
from style import C, ERR

TASKS=["single-3","multikey-2","multikey-3","multivalue","qa_1","cwe"]
METHODS=["FullKV","Random KV Drop","StreamingLLM postprefill","SnapKV","Quest p8","Quest p16"]
NATIVE_COLORS=[C[k] for k in ("fullkv","random","fullkv","snap","quest","quest_alt")]
NATIVE_MARKERS=["o","s","^","D","o","s"]


class Values:
    def __init__(self,root,out,figure):
        self.name="fig_"+figure
        self.out=out
        with (root/"results/paper/figure-values.csv").open() as f:
            self.rows={(r["panel"],r["row"],r["series"],r["role"]):r for r in csv.DictReader(f) if r["figure"]==figure}
        self.used={}

    def get(self,panel,row,series,role="value"):
        key=(panel,row,series,role)
        r=self.rows[key]
        self.used[key]=r
        return float(r["value"])

    def interval(self,*key):
        return [self.get(*key,role=s) for s in ("value","low","high")]

    def save(self,fig=None):
        assert self.rows and self.used.keys()==self.rows.keys(),self.rows.keys()-self.used.keys()
        self.out.mkdir(parents=True,exist_ok=True)
        rows=list(self.used.values())
        with (self.out/(self.name+".values.csv")).open("w",newline="") as f:
            w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        if fig is not None:
            style.save(fig,self.out,self.name)


def handle(label,col,marker="o",hollow=False):
    return Line2D([],[],marker=marker,ls="",ms=4,mec=col,mfc="white" if hollow else col,label=label)


def point(ax,at,interval,col,marker="o",hollow=False,vertical=False,ms=3.4):
    v,lo,hi=interval
    # Degenerate bootstrap intervals can miss a rounded official point by machine epsilon.
    if vertical:
        ax.vlines(at,lo,hi,color=col,lw=.8)
        ax.plot(at,v,marker=marker,mec=col,mfc="white" if hollow else col,ms=ms,clip_on=False)
    else:
        ax.hlines(at,lo,hi,color=col,lw=.85)
        ax.plot(v,at,marker=marker,mec=col,mfc="white" if hollow else col,ms=ms,clip_on=False)


def axis(ax,y,labels,xlabel,accuracy=False):
    ax.set_yticks(y,labels)
    ax.tick_params(axis="y",length=0)
    ax.set_xlabel(xlabel)
    if accuracy:
        ax.set_xlim(0,100)
        ax.set_xticks([0,50,100])
    style.xgrid(ax)


def tag(ax,s):
    ax.text(0,1.04,"("+s+")",transform=ax.transAxes,ha="left",va="bottom",weight="bold",fontsize=8)


def design(v):
    quota=v.get("quota","Replay prompt quota","positions")
    reserve=v.get("quota","Replay generated reserve","positions")
    v.save()
    (v.out/"design-quota.tex").write_text(r"\def\PromptQuota{"+f"{quota:,.0f}"+r"}\def\GeneratedReserve{"+f"{reserve:.0f}"+"}\n")


def native(v):
    fig,(a,b)=plt.subplots(1,2,figsize=(style.TEXT_WIDTH,3.65))
    fig.subplots_adjust(left=.09,right=.975,top=.93,bottom=.27,wspace=.77)
    for method,color,mk in zip(METHODS,NATIVE_COLORS,NATIVE_MARKERS):
        vals=[]
        for i,length in enumerate(["4K","8K","16K","32K","64K","128K"]):
            ci=v.interval("macro",length,method)
            vals.append(ci[0])
            point(a,i,ci,color,mk,vertical=True,ms=2.7)
        a.plot(range(6),vals,color=color,lw=.8,ls="--" if method.startswith("Streaming") else "-")
    a.set(ylim=(0,100),ylabel="Macro-average score (%)",xlabel="Context length",xticks=range(6),xticklabels=["4K","8K","16K","32K","64K","128K"])
    a.tick_params(axis="x",labelrotation=36)
    for yi,t in enumerate(TASKS[::-1]):
        for j,(method,col,mk) in enumerate(zip(METHODS,NATIVE_COLORS,NATIVE_MARKERS)):
            point(b,yi+(.32-.128*j),v.interval("tasks",t,method),col,mk,ms=2.8)
    axis(b,range(6),["CWE","QA-1","multivalue","multikey-3","multikey-2","single-3"],"128K score (%)",True)
    tag(a,"a"); tag(b,"b")
    fig.legend(handles=[handle(m.replace(" postprefill",""),c,k) for m,c,k in zip(METHODS,NATIVE_COLORS,NATIVE_MARKERS)],
               loc="lower center",ncol=3)
    v.save(fig)


def primary_effects(v):
    fig,ax=plt.subplots(figsize=(style.TEXT_WIDTH,2.42))
    fig.subplots_adjust(left=.40,right=.84,bottom=.18,top=.84)
    keys=["E1a","E1b","E2","E3","E5*"]
    labels=["SnapKV: true − blind question","SnapKV: true − mismatched question","Quest: per-step − frozen selection",
            "Quest: 8- vs 16-token pages","SnapKV: gold − random replacement"]
    scope=["multikey-2 · RQ1 signal","multikey-2 · RQ1 signal","multivalue · RQ2 timing",
           "multikey-3 · RQ2 unit","multikey-3 · RQ3 evidence"]
    for i,k in enumerate(keys[::-1]):
        for split,dy,mk in (("D",.15,"o"),("C",-.15,"s")):
            point(ax,i+dy,v.interval("effect",k,split),"black",mk,split=="D")
        counts=[int(v.get("counts",k,c)) for c in ("W","L","T")]
        ax.text(1.04,i,"/".join(map(str,counts)),transform=ax.get_yaxis_transform(),va="center")
    ax.text(1.04,1.03,"W/L/T (conf.)",transform=ax.transAxes,fontsize=7)
    ax.axvline(0,color="#999",lw=.6)
    axis(ax,[],[],"Paired difference (RULER points)")
    ax.set_ylim(-.55,4.55)
    for yi,label,sub in zip(range(5),labels[::-1],scope[::-1]):
        ax.text(-.025,yi+.16,label,transform=ax.get_yaxis_transform(),ha="right",va="center")
        ax.text(-.025,yi-.18,sub,transform=ax.get_yaxis_transform(),ha="right",va="center",color="#6B6B6B",fontsize=7)
    dn,cn=[int(v.get("sample","split",k)) for k in ("D","C")]
    fig.legend(handles=[handle(f"Development, n={dn}","black",hollow=True),handle(f"Confirmation, n={cn}","black","s")],
               loc="upper center",ncol=2)
    v.save(fig)


def rq1_signal(v):
    fig,(a,b,c)=plt.subplots(1,3,figsize=(style.TEXT_WIDTH,2.18),gridspec_kw={"width_ratios":[1,.95,1.12]})
    fig.subplots_adjust(left=.095,right=.975,top=.88,bottom=.36,wspace=.99)
    dn,cn=[int(v.get("sample","split",k)) for k in ("D","C")]
    arms=["Correct","Blind","Mismatched"]
    for i,arm in enumerate(arms):
        col=C["snap" if i==0 else "snap_alt"]
        for split,dx in (("Dev",-.19),("Conf",.19)):
            value,lo,hi=v.interval("score",arm,split)
            a.bar(i+dx,value,.35,color=col if split=="Dev" else "white",edgecolor=col)
            a.errorbar(i+dx,value,yerr=[[max(0,value-lo)],[max(0,hi-value)]],fmt="none",ecolor="black",lw=.7)
    a.set(xticks=range(3),xticklabels=["True","Blind","Mism."],ylim=(0,100),ylabel="Accuracy (%)")
    a.legend(handles=[Patch(fc=C["snap"],label=f"Dev, n={dn}"),Patch(fc="white",ec=C["snap"],label=f"Conf, n={cn}")],loc="upper right",borderpad=.1,handlelength=.7)
    keys=[("cwe","Dev"),("qa_1","Dev"),("niah_multikey_2","Dev"),("niah_multikey_2","Conf")]
    for i,(t,s) in enumerate(keys):
        point(b,i,v.interval("effects",t,s),"black","s" if s=="Conf" else "o",s=="Dev")
    axis(b,range(4),["CWE","QA-1","MK-2 dev","MK-2 conf"],"True − blind (points)")
    cats=["Assigned donor","Other needle","Absent number","No full number"]
    cols=[ERR["distractor"],ERR["other_needle"],ERR["absent"],ERR["nofull"]]
    for i,k in enumerate(arms[::-1]):
        left=0
        for cat,col in zip(cats,cols):
            n=v.get("errors",k,cat)
            c.barh(i,n,left=left,height=.6,color=col,edgecolor="white",lw=.4)
            left+=n
    c.set_xlim(0,150)
    axis(c,range(3),["Mism.","Blind","True"],"Conf. wrong answers")
    for ax,l in zip((a,b,c),"abc"): tag(ax,l)
    fig.legend(handles=[Patch(fc=col,label=lab) for col,lab in zip(cols,["Assigned donor’s value","Other needle’s value","Absent number","No complete number"])],
               ncol=2,loc="lower center")
    v.save(fig)


def rq2_timing(v):
    fig=plt.figure(figsize=(style.TEXT_WIDTH,3.10))
    g=fig.add_gridspec(2,2,left=.14,right=.98,bottom=.15,top=.85,wspace=.96,hspace=.86,width_ratios=[1.08,1])
    a,b,c=fig.add_subplot(g[:,0]),fig.add_subplot(g[0,1]),fig.add_subplot(g[1,1])
    tasks=TASKS[:5]
    specs=[("Snap Correct","SnapKV",C["snap"],"o"),("Quest frozen","Frozen",C["quest_alt"],"s"),
           ("Quest dynamic","Per-step",C["quest"],"o"),("Snap dense","SnapKV + dense 0–1",C["snap"],"o")]
    for yi,t in enumerate(tasks[::-1]):
        for j,(key,_,col,mk) in enumerate(specs):
            if key=="Snap dense" and t not in tasks[:2]: continue
            point(a,yi+.31-j*.19,v.interval("score",t,key),col,mk,key=="Snap dense")
    axis(a,range(5),["QA-1","multivalue","multikey-3","multikey-2","single-3"],"Development score (%)",True)
    names=["Frozen · missed","Frozen · both emitted","Per-step"]
    for i,k in enumerate(names):
        point(b,i,v.interval("emission",k,"IQR"),C["quest" if i==2 else "quest_alt"])
    axis(b,range(3),[f"{s} ({int(v.get('emission',k,'IQR','n'))})" for s,k in zip(["Missed","Both","Per-step"],names)],"Visible at emission (%)")
    for i,(arm,label,col,mk) in enumerate(specs[:3]):
        for j,clock in enumerate(("First","Across")):
            point(c,j+.19*(1-i),v.interval("visibility",arm,clock),col,mk)
    axis(c,[0,1],["First","Across"],"Complete target (%)")
    for ax,l in zip((a,b,c),"abc"): tag(ax,l)
    fig.legend(handles=[handle(label,col,mk,key=="Snap dense") for key,label,col,mk in specs],loc="upper center",ncol=4)
    v.save(fig)


def rq2_unit(v):
    fig,(a,b)=plt.subplots(2,1,figsize=(style.HALF_WIDTH,3.65))
    fig.subplots_adjust(left=.33,right=.965,top=.87,bottom=.15,hspace=.87)
    cells=["single-3 / dev","multikey-3 / conf","multikey-3 / dev"]
    for i,cell in enumerate(cells):
        for j,page in enumerate(("p8","p16")):
            point(a,i+.13-.26*j,v.interval("score",cell,page),C["quest" if j==0 else "quest_alt"],
                  "D" if cell.endswith("conf") else "o",cell.endswith("conf"))
    axis(a,range(3),["Single-3 dev","MK-3 conf","MK-3 dev"],"Accuracy (%)",True)
    for i,clock in enumerate(("Across","First")):
        for j,page in enumerate(("p8","p16")):
            for k,split in enumerate(("dev","conf")):
                point(b,i+.30-.39*j-.15*k,v.interval(clock,"multikey-3 / "+split,page),
                      C["quest" if j==0 else "quest_alt"],"D" if k else "o",bool(k))
    axis(b,[-1,0,1],["Single-3","MK-3 across","MK-3 first"],"Visible distractor slots (%)")
    b.set_ylim(-1.33,1.52)
    b.text(.03,-1,"no labeled distractors",transform=b.get_yaxis_transform(),ha="left",va="center",fontsize=7.5)
    fig.legend(handles=[handle("8-token pages",C["quest"]),handle("16-token pages",C["quest_alt"])],loc="upper center",ncol=2)
    tag(a,"a"); tag(b,"b")
    v.save(fig)


def rq3_evidence(v):
    fig=plt.figure(figsize=(style.TEXT_WIDTH,4.35))
    g=fig.add_gridspec(2,2,left=.226,right=.978,top=.94,bottom=.19,wspace=1.24,hspace=.75,height_ratios=[1.42,1])
    a,b,c=fig.add_subplot(g[0,0]),fig.add_subplot(g[0,1]),fig.add_subplot(g[1,0])
    sub=g[1,1].subgridspec(2,1,hspace=1.58)
    d,e=fig.add_subplot(sub[0]),fig.add_subplot(sub[1])
    for ax,t in ((a,"multikey-3"),(b,"qa_1")):
        mk=t=="multikey-3"
        rows=([("Original","SnapKV","snap"),("Random development","+ random tokens","random"),("Gold development","+ gold value","gold")] if mk
              else [("FullKV","FullKV","fullkv"),("Original","SnapKV","snap")])
        rows+=[("Snap + Gold (corrected)","+ gold "+("sentence" if mk else "document"),"gold"),("Gold only","Gold only","gold_ctx"),
               ("Gold + Random","Gold + random context","gold_ctx")]
        if not mk: rows.append(("Oracle","In-place oracle","oracle"))
        for yi,(k,label,color) in enumerate(rows[::-1]):
            col=C[color]
            ci=v.interval("score",t,k)
            hatch="////" if k=="Gold only" else ".." if k=="Oracle" else None
            ax.barh(yi,ci[0],.57,color="white" if hatch else col,edgecolor=col,lw=.6,hatch=hatch)
            point(ax,yi,ci,"black",ms=1.3)
            if k.endswith(" development"):
                point(ax,yi+.16,v.interval("score",t,k.replace("development","confirmation")),"black","D",True)
            if k=="Snap + Gold (corrected)":
                point(ax,yi+.38,v.interval("score",t,"Snap + Gold + prefix"),"black","v",ms=3)
        axis(ax,range(len(rows)),[r[1] for r in rows[::-1]],"Accuracy (%), "+("MK-3" if mk else "QA-1"),True)
    labels=["+ gold value (conf.)","+ gold sentence","Gold only","Gold + random context"]
    arms=["Gold value (conf.)","Snap + Gold (corrected)","Gold only","Gold + Random"]
    cats=["Repetition","True prefix","Other"]
    for i,k in enumerate(arms[::-1]):
        left=0
        for cat,col in zip(cats,[ERR["repetition"],ERR["prefix"],ERR["other"]]):
            n=v.get("errors",k,cat)
            c.barh(i,n,left=left,height=.55,color=col,edgecolor="white",lw=.4)
            left+=n
    axis(c,range(4),labels[::-1],"Wrong answers")
    for ax,measure,label in ((d,"distractor_fraction","Distractor fraction (Δ)"),(e,"complete_sentences","Complete sentences / head (Δ)")):
        point(ax,0,v.interval("composition",measure,"paired"),C["gold"])
        ax.set(yticks=[],xlabel=label)
        ax.locator_params(axis="x",nbins=3)
        style.xgrid(ax)
    for ax,l in zip((a,b,c,d),"abcd"): tag(ax,l)
    dn,cn=[int(v.get("sample","split",k)) for k in ("D","C")]
    fig.legend(handles=[Patch(fc=C["snap"],label=f"Development, n={dn}"),handle(f"Confirmation, n={cn}","black","D",True),handle("Restored prefix","black","v"),
               *[Patch(fc=ERR[k],label=l) for k,l in zip(("repetition","prefix","other"),cats)]],
               loc="lower center",ncol=3)
    v.save(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    a=parser.parse_args()
    style.setup()
    for function in (design,native,rq1_signal,rq2_timing,rq2_unit,rq3_evidence,primary_effects):
        function(Values(a.repo,a.out,function.__name__))
