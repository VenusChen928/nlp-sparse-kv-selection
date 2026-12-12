"""Generate the booktabs exhibits, with one ledger binding per displayed quantity."""
import argparse
import csv
from cell_numbers import TOKEN
from pathlib import Path

END=r" \\"
TODO=r"\todo{verify}"


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path,rows,fields):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fields,lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def p_fmt(v):
    if v>=.001: return f"{v:.3f}"
    m,e=f"{v:.0e}".split("e")
    return rf"${m}\times 10^{{{int(e)}}}$"


def text(s):
    return str(s).replace("_",r"\_").replace("%",r"\%").replace("≤",r"$\leq$").replace("×",r"$\times$").replace("−",r"$-$")


def task(s):
    return s.removeprefix("niah_").replace("single_","single-").replace("multikey_","multikey-").replace("qa_","QA-").replace("cwe","CWE")


def group(name,n):
    return r"\midrule "+rf"\multicolumn{{{n}}}{{@{{}}l}}{{\textit{{{name}}}}}"+END


def line(*cells):
    return " & ".join(cells)+END


class Tables:
    def __init__(self,root,out):
        self.root,self.out=root,out
        self.data=root/"report/data"
        self.ledger={r["id"]:r for r in read(root/"report/numbers.csv")}
        self.bind={(r["asset"],int(r["row"]),r["column"]):r["id"] for r in read(self.data/"table-bindings.csv")}
        self.means={r["meaning"]:k for k,r in self.ledger.items() if r["asset"]=="Reference"}
        self.points={(r["figure"],r["panel"],r["row"],r["series"],r["role"]):r["id"] for r in read(root/"results/paper/figure-values.csv")}
        self.used=[]
        out.mkdir(parents=True,exist_ok=True)

    def number(self,ident,fmt="g"):
        r=self.ledger[ident]
        v=float(r["value"])
        self.used.append(dict(id=ident,value=r["value"],meaning=r["meaning"]))
        return p_fmt(v) if fmt=="p" else format(v,fmt)

    def data_rows(self,sheet):
        return enumerate(read(self.data/(sheet+".csv")),1)

    def cell(self,sheet,i,col,fmt="g"):
        return self.number(self.bind[sheet,i,col],fmt)

    def val(self,fig,panel,row,series,role="value",fmt="g"):
        return self.number(self.points[fig,panel,row,series,role],fmt)

    def terms(self,sheet,i,colnum,value):
        index=iter(range(len(TOKEN.findall(value))))
        return TOKEN.sub(lambda m:self.number(f"T-{sheet}-{i}-{colnum}-{next(index)}"),value)

    def save(self,name,label,facts,headers,spec,body,long=False):
        intro=[r"\begingroup\small\setlength{\tabcolsep}{2pt}\renewcommand{\arraystretch}{1.08}",
               "% TODO authors — "+facts]
        tab=r"\begin{tabularx}{\linewidth}{@{}"+spec+"@{}}" if "X" in spec else r"\begin{tabular}{@{}"+spec+"@{}}"
        cap=r"\caption{\textit{TODO authors}}"+rf"\label{{{label}}}"
        if long:
            top=[r"\begin{longtable}{@{}"+spec+"@{}}",cap+END,r"\toprule",line(*headers),r"\midrule\endfirsthead",
                 r"\toprule",line(*headers),r"\midrule\endhead",r"\bottomrule\endfoot"]
            lines=intro+top+body+[r"\end{longtable}"]
        else:
            lines=[r"\begin{table}[htbp]\centering"]+intro+[cap,tab,r"\toprule",line(*headers),r"\midrule"]+body+[r"\bottomrule",r"\end{tabularx}" if "X" in spec else r"\end{tabular}"]
        lines+=[r"\endgroup"]+([] if long else [r"\end{table}"])
        (self.out/(name+".tex")).write_text("\n".join(lines)+"\n")
        write_csv(self.out/(name+".values.csv"),self.used,["id","value","meaning"])
        self.used=[]


def elements(t):
    base="RULER/pred_pipeline/inference.py:run_fullkv_case"
    kv="kvdrop/fixed2048/run_ruler.py:exact_random_window_keep_mask"
    prune="kvdrop/common/kvdrop_utils.py:prune_past_key_values"
    stream="streamingLLM/common/cache_policy.py:"
    snap="snapkv/common/"
    quest="quest/common/"
    methods=[
        ("FullKV",["Dense query--key attention","Every step","All tokens","Retained","All"],[base]*5),
        ("Random KV Drop",["Seeded random windows","After prefill","Shared window mask","Evicted","None"],
         [kv,"kvdrop/common/kvdrop_utils.py:run_kv_drop_generation_case",kv,prune,prune]),
        ("StreamingLLM",["Sink and recency","After prefill and during decode","Token position","Evicted","None"],
         [stream+"start_recent_indices","streamingLLM/common/generation.py:run_streaming_case",stream+"start_recent_indices",stream+"compact_start_recent_cache",stream+"compact_start_recent_cache"]),
        ("SnapKV",["Pooled attention of final queries","After prefill","Token per head","Evicted","None"],
         [snap+"policy.py:snapkv_attention_votes, pooled_votes",snap+"qwen3_snapkv.py:_compress_prefill_cache",snap+"policy.py:select_snapkv_indices",snap+"policy.py:compress_prompt_kv",snap+"qwen3_snapkv.py:enable_qwen3_snapkv_attention"]),
        ("Quest",["Query and page extrema","Every step","Page per head","Retained","First two"],
         [quest+"metadata.py:grouped_quest_page_scores",quest+"qwen3_quest.py:_quest_qwen3_forward",quest+"metadata.py:select_quest_pages",quest+"qwen3_quest.py:_metadata_gather_attention",quest+"qwen3_quest.py:enable_qwen3_quest_attention"])]
    heads=["Method","Scoring signal","Selection timing","Selection unit","Unselected KV","Dense layers"]
    body=[]
    for name,vals,sources in methods:
        body.extend("% "+name+" — "+col+" — src/native/"+src for col,src in zip(heads[1:],sources))
        body.append(line(name,*vals))
    body.append(group("Additional methods",6))
    for name in ("H2O","TOVA","PyramidKV","InfLLM"): body.append(line(name,*([TODO]*5)))
    t.save("tab_elements","tab:elements","Native access after dense prefill. Identify timing, selection unit, cache fate and dense decoding layers.",heads,"lXXXXX",body)


def experiments(t):
    H="Holm-5"; D="Dev. expl."; P="Post hoc"
    # Split sizes from the registered split ledger. Each listed task uses this sample size.
    n=t.cell("T-primary",1,"D n"); m=t.cell("T-primary",1,"C n")
    both="D "+n+" / C "+m; dev="D "+n
    groups=[
        ("RQ1 — scoring signal",[
            ("E1a","Signal","SnapKV","True / blind","MK-2",both,H,"Fig. RQ1"),
            ("E1b","Signal","SnapKV","True / mismatched","MK-2",both,H,"Fig. RQ1"),
            ("E1","Signal","SnapKV","True / blind","CWE, QA-1",dev,D,"Fig. RQ1")]),
        ("RQ2 — timing and unit",[
            ("E2","Timing","Quest","Per-step / frozen","Multi-value",both,H,"Timing"),
            ("E2","Timing","Quest","Per-step / frozen","QA-1",dev,D,"Timing"),
            ("X1","Timing","Quest, SnapKV","Frozen / per-step / SnapKV","Single-3, MK-2, MK-3, multi-value (E2 reuse)",dev,P,"Timing"),
            ("X3","Access","SnapKV","Original / dense early layers","Single-3, MK-2",dev,P,"Timing"),
            ("E3","Unit","Quest","8- / 16-token pages","MK-3",both,H,"Unit"),
            ("E3","Unit","Quest","8- / 16-token pages","Single-3",dev,D,"Unit")]),
        ("RQ3 — evidence and surrounding context",[
            ("E5*","Evidence","SnapKV","+ gold value / + random tokens","MK-3",both,H,"RQ3"),
            ("Five-arm","Context","SnapKV","Original, gold, prefix, random, gold only","MK-3, QA-1",dev,P,"RQ3"),
            ("Prefix","Prefix","SnapKV","Gold + prefix / random context","MK-3, QA-1",dev,P,"RQ3"),
            ("In-place","Access","Oracle","Annotated mask / replay reference","QA-1",dev,P,"RQ3")])]
    body=[]
    for title,rows in groups:
        body.append(group(title,7))
        for key,el,host,arms,tasks,split,status,exhibit in rows:
            tag={"Fig. RQ1":"fig:rq1","Timing":"fig:rq2-timing","Unit":"fig:rq2-unit","RQ3":"fig:rq3"}[exhibit]
            body.append(line(key+" / "+el,host,arms,tasks,split,status,r"Fig.~\ref{"+tag+"}"))
    t.save("tab_experiments","tab:experiments","128K matched replay except the historical gold in-place diagnostic. D = development, C = confirmation. Holm-5 is confirmatory on confirmation, Dev. expl. means development exploratory, Post hoc means post hoc exploratory. The published five-arm panel reuses earlier arms.",
           ["ID / element","Host","Arms","Tasks","Split / $n$","Status","Exhibit"],"XXXXXXX",body)


def primary(t):
    sheet="T-primary"; body=[]
    names=["True $-$ blind","True $-$ mismatched","Per-step $-$ frozen","8- $-$ 16-token pages","Gold $-$ random tokens"]
    for i,r in list(t.data_rows(sheet))[:5]:
        if i in (1,3,5): body.append(group({1:"RQ1 — scoring signal (SnapKV)",3:"RQ2 — timing and unit (Quest)",5:"RQ3 — evidence (SnapKV)"}[i],7))
        cells=[names[i-1],r["Task"]]
        for s,fmt in (("D",".1f" if i==3 else ".0f"),("C",".1f")):
            vals=[t.cell(sheet,i,s+" "+c,fmt) for c in ("Δ","Low","High")]
            cells.extend([f"+{vals[0]} [{vals[1]}, {vals[2]}]",t.cell(sheet,i,s+" Holm p","p")])
        cells.append("/".join(t.cell(sheet,i,"C "+c) for c in ("W","L","T")))
        body.append(line(*cells))
    dn=t.cell(sheet,1,"D n"); cn=t.cell(sheet,1,"C n")
    t.save("tab_primary","tab:primary","Five registered pairs, matched replay. Development and confirmation have separate Holm families. Report paired percentile 95% intervals, W/L/T orientation, exact McNemar or paired sign permutation for partial credit, and corrected E5 identity reuse.",
           ["Contrast","Task",rf"\shortstack{{Dev. ($n={dn}$)\\$\Delta$ [95\% CI]}}",r"$p_{\rm Holm}$",rf"\shortstack{{Conf. ($n={cn}$)\\$\Delta$ [95\% CI]}}",r"$p_{\rm Holm}$","W/L/T"],"llrrrrr",body)


def rq3(t):
    sheet="T-RQ3"; body=[group("RQ3 — development",8)]
    cols=["Original","Snap + Gold (corrected)","Snap + Gold + prefix","Gold + Random","Gold only"]
    for i,r in t.data_rows(sheet):
        pairs=[]
        for left,right in ((cols[1],cols[0]),(cols[2],cols[3])):
            j,=[j for j,v in t.data_rows("T-exploratory") if (v["Task"],v["Left"],v["Right"])==(r["Task"],left,right)]
            wlt="/".join(t.cell("T-exploratory",j,c) for c in "WLT")
            pairs.append(r"\shortstack{"+wlt+r"\\"+t.cell("T-exploratory",j,"Exact p","p")+"}")
        body.append(line(task(r["Task"]),*[t.cell(sheet,i,c,".0f") for c in cols],*pairs))
    t.save("tab_rq3","tab:rq3","Official percentages on the same development items. Gold is the entire sentence or document. A = corrected Snap+Gold minus Original. B = Snap+Gold+prefix minus Gold + random context. Each contrast cell gives W/L/T over exact unadjusted p.",
           ["Task","SnapKV",r"\shortstack{+ gold}",r"\shortstack{+ gold\\+ prefix}",r"\shortstack{Gold +\\random context}","Gold only",r"\shortstack{A: W/L/T\\$p$}",r"\shortstack{B: W/L/T\\$p$}"],"lrrrrrrr",body)


def design(t):
    def effect(i): return t.cell("T-primary",i,"C Δ",".1f")
    size=t.cell("T-primary",1,"C n")
    g=t.number(next(k for k,r in t.ledger.items() if r["meaning"]=="niah_multikey_3 / distractor_fraction / summary | median"),".3f")
    a=t.cell("T-RQ3",1,"Snap + Gold + prefix"); b=t.cell("T-RQ3",1,"Gold + Random")
    body=[line("Signal","True minus blind and mismatched: +"+effect(1)+" and +"+effect(2)+" points.","MK-2, confirmation ($n="+size+"$).",""),
          line("Timing","Per-step minus frozen: +"+effect(3)+" points.","Multivalue, confirmation ($n="+size+"$).",""),
          line("Unit","8- minus 16-token pages: +"+effect(4)+" points.","MK-3, confirmation ($n="+size+"$).",""),
          line("Filler","Snap + gold + prefix: "+a+" vs "+b+" for Gold + random context on QA-1. MK-3 distractor fraction difference: "+g+".","Paired development, $n="+t.cell("T-RQ3",1,"n")+"$ per task. Access only.","")]
    t.save("tab_design","tab:design","T2 evidence and scope. Authors fill the design implication. The composition contrast is post hoc and descriptive.",
           ["Element","Evidence","Scope","Design implication"],"lXXX",body)


def composition(t):
    measures = {
        "niah_multikey_3": [
            ("distractor_fraction", "Fraction in distractor key or value positions"),
            ("complete_sentences", "Complete distractor sentences per head"),
            ("complete_values", "Complete distractor values per head"),
            ("mean_run", "Mean contiguous filler run length (tokens)")],
        "qa_1": [
            ("distinct_documents", "Distinct non-gold documents per head"),
            ("bm25_top5_fraction", "Fraction in the five highest-ranked non-gold documents (BM25)"),
            ("mean_run", "Mean contiguous filler run length (tokens)")],
    }
    conditions = [
        ("Original", "SnapKV"), ("Snap+Gold", "SnapKV + gold"),
        ("Snap+Gold+prefix", "SnapKV + gold + prefix"),
        ("G+Random", "Gold + random context"), ("G-only", "Gold only")]
    ids = {r["meaning"]: k for k, r in t.ledger.items() if r["asset"] == "A1 composition"}
    def interval(key, fields):
        values = [t.number(ids[key+" | "+field], ".4f" if fraction else ".3f") for field in fields]
        return f"{values[0]} [{values[1]}, {values[2]}]"
    body = []
    for raw, metrics in measures.items():
        for metric, label in metrics:
            fraction = "fraction" in metric
            body.append(group(task(raw)+" --- "+label, 4)+"*")
            for condition, display in conditions:
                key = f"{raw} / {condition} / {metric}"
                quartiles = interval(key, ("median", "q1", "q3")) if key+" | median" in ids else "—"
                delta = p = ""
                if condition == "Snap+Gold+prefix":
                    pair = f"{raw} / {metric} / summary"
                    delta = interval(pair, ("median", "ci_low", "ci_high"))
                    p = t.number(ids[pair+" | exact_p"], "p")
                body.append(line(display, quartiles, delta, p)+("*" if condition != "G-only" else ""))
    t.save("tab_composition", "app:composition",
           "Seven pre-declared exploratory measures on development items. Item means average heads. "
           "Paired difference is SnapKV + gold + prefix minus gold + random context. "
           "Give the paired bootstrap interval. Group p compares these differences for random-only wins "
           "and all other items (unadjusted exact two-sided rank-sum). Empty filler makes fractions "
           "and run lengths undefined; count measures are zero.",
           ["Condition", "Median [Q1, Q3]", r"Paired difference [95\% CI]", "Group $p$"],
           "lrrr", body, True)


def native(t):
    lengths=[4096,8192,16384,32768,65536,131072]
    methods=["FullKV","Random KV Drop","StreamingLLM postprefill","SnapKV","Quest p8","Quest p16"]
    src=read(t.root/"results/ruler_baselines/scores_by_task_length.csv")
    tasks=list(dict.fromkeys(r["task"] for r in src))
    body=[]
    for length in lengths:
        body.append(group(f"Native access — {length//1024}K",7))
        for raw in tasks:
            partial=raw in ("niah_multivalue","niah_multiquery","cwe","fwe","vt")
            vals=[t.number(t.means[f"{raw} / {length} / {m} / official score"],".1f" if partial else ".0f") for m in methods]
            body.append(line(task(raw),*vals))
        body.append(line(r"\textit{Macro-average}",*[t.val("native","macro",f"{length//1024}K",m,fmt=".1f") for m in methods]))
    t.save("tab_native_full","app:native","Official native RULER_50 scores, all thirteen tasks at six context lengths and equal-task macro-averages. Partial credit shown to one decimal.",
           ["Task","FullKV","Random drop","StreamingLLM","SnapKV","Quest p8","Quest p16"],"lrrrrrr",body,True)


def appendices(t):
    sheet="T-anchors"; body=[]
    for i,r in t.data_rows(sheet):
        fmt=".1f" if r["Task"] in ("multivalue","cwe") else ".0f"
        body.append(line(task(r["Task"]),r["Native method"],*[t.cell(sheet,i,c,fmt) for c in ("Native","Replay","Δ")],
                         "/".join(t.cell(sheet,i,c) for c in ("Higher","Lower","Tied"))))
    t.save("tab_anchors","app:anchors","Official native versus matched replay scores on paired development items. Delta and H/L/T are replay relative to native. FullKV maps to all-visible, SnapKV to Original and Quest to per-step.",
           ["Task","Method","Native","Replay",r"$\Delta$","H/L/T"],"llrrrr",body)
    sheet="A-E5-versions";body=[]
    for i,r in t.data_rows(sheet):
        fmt=".0f" if r["Split"]=="development" else ".1f"
        vals=[t.cell(sheet,i,c,fmt) for c in ("Gold","Random","Δ","Low","High")]
        body.append(line(r["Evicted ranks"].replace(" · "," / "),r["Split"].title(),vals[0],vals[1],
                         f"{vals[2]} [{vals[3]}, {vals[4]}]",t.cell(sheet,i,"Holm p","p"),
                         "/".join(t.cell(sheet,i,c) for c in "WLT")))
    t.save("tab_e5_versions","app:e5-versions","Archived defective high-rank eviction and corrected low-rank eviction on reused identities. Gold value versus matched random replacement. Each version has its own recomputed five-test family.",
           ["Eviction","Split","Gold","Random",r"$\Delta$ [95\% CI]",r"$p_{\rm Holm}$","W/L/T"],"llrrrrr",body)
    sheet="A-oracle";body=[]
    for i,r in t.data_rows(sheet):
        body.append(line(task(r["Task"]),*[t.cell(sheet,i,c) for c in ("Length","n","Median tokens","Max tokens","Above 1,920","Max excess")]))
    t.save("tab_oracle_budget","app:oracle-budget","Realized visible prompt tokens on the historical annotated oracle, versus the matched prompt cap. Include excess and number above cap.",
           ["Task","Length","$n$","Median","Maximum","Above cap","Max. excess"],"lrrrrrr",body)
    sheet="A-controls";body=[]
    for raw,label in (("single-3","single-3"),("multikey-2","MK-2")):
        body.append(line("Control","X3 / "+label,"Dense early layers: official score",
                         t.val("rq2_timing","score",raw,"Snap dense"),t.cell("T-primary",1,"D n")))
    for i,r in t.data_rows(sheet):
        body.append(line(r["Status"],r["Check"].replace("qa_1","QA-1"),text(r["Quantity"]),t.cell(sheet,i,"Value"),t.cell(sheet,i,"n")))
    t.save("tab_controls","app:controls","X3 dense-layer control. X4 and X5 are superseded after the corrected eviction and prefix controls. 3a is a reproduction of the archived defective implementation.",
           ["Status","Control","Measure","Value","$n$"],"lXXrr",body)
    sheet="A-split";body=[]
    for i,r in t.data_rows(sheet):
        body.append(line(r["Task"],*[t.cell(sheet,i,k) for k in ("Pool","Accepted","Replacements","Missing")],
                         t.terms(sheet,i,0,r["Desired offsets"]),t.terms(sheet,i,1,r["Fallback order"])))
    t.save("tab_confirmation_sampling","app:confirmation-sampling","Fixed150 selection from the registered 500-item pool per task. Include systematic offsets, deterministic fallback and multivalue replacements. Corrected E5 reuses sealed identities.",
           ["Task","Pool","Accepted","Replaced","Missing","Offsets","Fallback order"],"lrrrrll",body)
    sheet="T1-resources";body=[];last=None
    for i,r in t.data_rows(sheet):
        protocol=r["Protocol"]
        if last!=protocol:
            body.append(group(protocol,7));last=protocol
        def resource(col):
            if (sheet,i,col) in t.bind:
                return t.cell(sheet,i,col,".4g")
            return text(t.terms(sheet,i,1,r[col]) if col=="Prompt KV GiB" else r[col])
        body.append(line(text(r["Method or arm"]),resource("Prompt KV GiB"),text(t.terms(sheet,i,0,r["Visible / head / step"])),
                         resource("Dense layers"),resource("Extrema GiB"),resource("ID MiB¹"),text(r["Frequency"])))
    body.append(group("Nominal geometry",7))
    for i,r in t.data_rows("T1-geometry"):
        body.append(r"\multicolumn{4}{l}{"+text(r["Geometry"])+"} & "+r"\multicolumn{3}{l}{"+t.cell("T1-geometry",i,"Value")+"}"+END)
    t.save("tab_resources","app:resources","T1 nominal physical KV GiB, per-head visible slots, dense layers, extrema GiB, index MiB and refresh frequency. Define T, B, M, g, V and R. No runtime measurements.",
           ["Method / arm","KV GiB","Visible","Dense","Extrema","ID MiB","Frequency"],"p{1.16in}rp{.90in}rrrp{.97in}",body,True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    tables=Tables(a.repo.resolve(),a.out)
    for f in (elements,experiments,primary,rq3,design,composition,native,appendices): f(tables)
