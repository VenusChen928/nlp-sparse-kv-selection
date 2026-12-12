"""Bind factual writing claims to checked report measurements, with scope and limitations."""
import argparse
import csv
from pathlib import Path
from report_inputs import qa1_filler_note

ROOT = Path(__file__).resolve().parents[1]
DEV = "Descriptive development comparison"
POST = "Post hoc exploratory, unadjusted"
PRIMARY = "Registered five-test family, Holm within each split"


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def claims(report):
    data = report/"data"
    ledger = {r["id"]:r for r in read(report/"numbers.csv")}
    figs = {(r["asset"],r["panel"],r["category"],r["series"]):r["id"] for r in read(data/"figure-data.csv")}
    bindings = {(r["asset"],int(r["row"]),r["column"]):r["id"] for r in read(data/"table-bindings.csv")}
    output = []

    def table(asset, selector, *columns):
        i, = [i for i,r in enumerate(read(data/(asset+".csv")),1) if all(r[k]==v for k,v in selector.items())]
        return [bindings[asset,i,col] for col in columns]

    def fig(asset, panel, category, *series):
        return [figs[asset,panel,category,s] for s in series]

    def add(claim,experiment,ids,status,scope,limit):
        fields = []
        for ident in ids:
            r = ledger[ident]
            label = r["meaning"].replace(" | "," / ")
            fields.append(f"{label} = {r['value']} (n={r['n']}, {r['dataset']}, {r['protocol']})")
        output.append(dict(claim=claim,experiment=experiment,key_numbers="; ".join(fields),
                           statistical_status=status,scope=scope,known_limitations=limit,numbers_ids="|".join(ids)))

    add("FullKV had the highest native macro-average at 128K, followed by Quest p8.", "Phase 1",
        fig("F1","Length profile","128K","FullKV","Quest p8","Quest p16","SnapKV","StreamingLLM postprefill","Random KV Drop"),
        "Descriptive native reproduction","Thirteen equally weighted RULER tasks at 128K; 50 examples per task.",
        "Official accuracy under each native access policy; speed and memory were not measured here.")
    add("Native FullKV macro-average declined between 4K and 128K.", "Phase 1",
        fig("F1","Length profile","4K","FullKV")+fig("F1","Length profile","128K","FullKV"),
        "Descriptive native reproduction","Two endpoints of the six-length series.","Task averages can hide different length profiles.")
    primary_rows = read(data/"T-primary.csv")[:5]
    statements = [
        ("SnapKV scored higher with the true question than with the blind suffix on multikey-2.","E1a","One retrieval task and one SnapKV scoring setup."),
        ("SnapKV scored higher with the true question than with the mismatched suffix on multikey-2.","E1b","The same items also enter E1a."),
        ("Refreshing Quest pages increased the four-value retrieval score relative to freezing the first selection.","E2","Partial credit per reference value; both arms use the same initial pages."),
        ("Eight-token Quest pages scored higher than sixteen-token pages on multikey-3.","E3","The page comparison uses the Quest extrema estimator."),
        ("Restoring the answer value scored higher than inserting random tokens after the same low-rank evictions.","E5 corrected",
         "The corrected execution reused confirmation identities previously scored under the defective rule.")]
    for r,(claim,exp,limit) in zip(primary_rows,statements,strict=True):
        cols = [s+" "+v for s in ("D","C") for v in ("Δ","Low","High","Holm p","W","L","T")]
        add(claim,exp,table("T-primary",{"Contrast":r["Contrast"]},*cols),PRIMARY,
            r["Task"]+" at 128K under matched replay; development and fixed150 confirmation.",limit)
    for task in ("cwe","qa_1"):
        add(f"Correct scored higher than Blind on the {task} development contrast.","E1 secondary",
            fig("F2","Transfer and contrast",task,"Correct","Blind"),DEV,
            task+" at 128K.","No transfer test in the confirmation family.")
    add("Most mismatched-suffix confirmation errors contained a number absent from the labeled needles.","E1 error audit",
        fig("F2","Error composition","Conf Mismatched","Assigned donor","Other needle","Absent number","No full number"),
        "Descriptive error counts","Multikey-2 at 128K.","Output categories describe generated text and do not identify the attended span.")
    for task in ("single-3","multikey-2","multikey-3"):
        add(f"Quest Dynamic outscored Quest Frozen on {task} development items.","X1",
            table("T-exploratory",{"Task":task,"Left":"Quest frozen","Right":"Quest dynamic"},
                  "Left score","Right score","W","L","T","Exact p"),POST,
            task+" at 128K; wins are oriented Frozen minus Dynamic.","This manipulation tests the Quest p8 refresh rule.")
    add("QA-1 Frozen and Dynamic had the same development score.","E2 secondary",
        fig("F3","Selection frequency","qa_1","Quest frozen","Quest dynamic"),DEV,"QA-1 at 128K.",
        "Equal aggregate scores can mask item-level differences.")
    for task in ("single-3","multivalue"):
        add(f"The mean fraction of heads with the full target on {task} increased across steps for Dynamic and stayed constant for Frozen.",
            "RQ2 visibility",fig("F3",task+" visibility","Quest dynamic","First","Across")+
            fig("F3",task+" visibility","Quest frozen","First","Across"),DEV,
            task+" at 128K; first step and mean over observed steps.","Generated lengths can differ between arms.")
    add("Both Quest page sizes achieved full development credit on single-3.","E3 secondary",
        fig("F4","Official score","single-3 / dev","p8","p16"),DEV,"Single-3 at 128K.","Ceiling performance limits this contrast.")
    add("Eight-token pages exposed fewer labeled distractor tokens than sixteen-token pages on multikey-3.","E3 exposure",
        fig("F4","Distractor exposure","multikey-3 / conf","p8","p16"),"Descriptive confirmation quantity",
        "Multikey-3 at 128K, fraction of visible prompt slots.","Exposure is observational within the page-size intervention.")
    for t in ("qa_1","multikey-3"):
        add(f"Random surrounding context outscored corrected Snap-selected surrounding content on {t}.","RQ3 four arms",
            table("T-RQ3",{"Task":t},"Original","Snap + Gold (corrected)","Gold + Random","Gold only")+
            table("T-exploratory",{"Task":t,"Left":"Gold + Random","Right":"Snap + Gold (corrected)"},"W","L","T","Exact p"),POST,
            t+" at 128K; full document or full sentence visible in all three Gold arms.",
            "Full-prefix coverage differs in this four-arm comparison; G-only has a smaller prompt mask.")
        add(f"Corrected Snap + Gold had higher observed accuracy than Original on {t}.","RQ3 restoration",
            table("T-exploratory",{"Task":t,"Left":"Snap + Gold (corrected)","Right":"Original"},
                  "Left score","Right score","W","L","T","Exact p"),POST,
            t+" at 128K.","Gold restoration also displaces the lowest-ranked eligible context positions.")
        new = "Snap + Gold + prefix"
        for right,claim,limit in (
            ("Snap + Gold (corrected)",f"Forcing the full prefix preserved the aggregate corrected Gold score on {t}.",
             "A zero observed difference on this panel does not establish equivalence."),
            ("Gold + Random",f"Random surrounding context outscored Snap-selected context with the complete prefix visible in both arms on {t}.",
             "The two arms match gold, prefix, protected tail and prompt width. Their remaining positions follow different selection rules.")):
            ids = table("T-exploratory",{"Task":t,"Left":new,"Right":right},"Left score","Right score","W","L","T","Exact p")
            if t == "qa_1" and right == "Gold + Random":
                limit = qa1_filler_note()
                ids.extend(k for k,r in ledger.items() if r["meaning"].startswith("QA-1 filler pool / "))
            add(claim,"RQ3 final prefix control",ids,POST,t+" at 128K, RULER_50 development.",limit)
    add("The QA-1 in-place oracle scored higher than the all-visible replay anchor.","RQ3 oracle",
        table("T-family-QA-CWE-128K",{"Task":"qa_1","Method or oracle":"gold inplace mask"},"FullKV","Method score","Mean Δ"),
        "Descriptive annotated diagnostic","Same QA-1 development items at 128K.",
        "Annotations determine one mask shared by all heads; the mask includes different scaffold tokens from G-only.")
    for task in ("qa_1","qa_2","cwe"):
        claim = ("Every 128K CWE oracle mask exceeded the sparse prompt budget." if task=="cwe" else
                 f"Every 128K {task} oracle mask fit within the sparse prompt budget.")
        add(claim,"Oracle budget audit",table("A-oracle",{"Task":task,"Length":"131072"},"Median tokens","Max tokens","Above 1,920","Max excess"),
            "Descriptive annotated diagnostic",task+" at 128K.","The oracle imposes no budget; CWE is compared only with FullKV.")
    add("Native SnapKV lost more FullKV-correct items on single-3 than on QA-1.","Phase 1 task families",
        table("T-family-NIAH-128K",{"Task":"single-3","Method":"SnapKV"},"FullKV","Method score","Sparse-only wrong")+
        table("T-family-QA-CWE-128K",{"Task":"qa_1","Method or oracle":"SnapKV"},"FullKV","Method score","Method-only wrong"),
        "Descriptive paired counts","Two binary tasks at 128K.","FullKV accuracy differs between tasks.")
    for task in ("cwe","fwe"):
        add(f"Native SnapKV had more item-level decreases than increases relative to FullKV on {task}.","Phase 1 partial credit",
            table("T-family-QA-CWE-128K",{"Task":task,"Method or oracle":"SnapKV"},"FullKV","Method score","Higher","Lower","Tied","Mean Δ"),
            "Descriptive paired differences",task+" at 128K.","A partial-credit loss can occur even when both methods recover some words.")
    add("At nominal 128K, native SnapKV retained less prompt KV than native Quest, which also stored page extrema.","Resource accounting",
        sum((table("T1-resources",{"Method or arm":m},"Prompt KV GiB","Extrema GiB","Dense layers") for m in ("SnapKV","Quest p8","Quest p16")),[]),
        "Analytical tensor geometry","Qwen3-4B BF16; GiB per sequence.","Excludes allocator overhead and weights; no throughput measurement.")
    add("QA-1 SnapKV scored lower in matched replay than under its native protocol.","Anchor comparison",
        table("T-anchors",{"Task":"qa_1","Native method":"SnapKV"},"Native","Replay","Higher","Lower","Tied"),
        "Descriptive paired comparison","QA-1 at 128K.","Native generation and sparse replay differ at the first generated token.")
    add("Multikey-3 passed E0 after including equality at the BF16 tie boundary on the saved qualification outputs.","E0 readjudication",
        table("A-E0",{"Task":"multikey-3"},"Items","Original ties","Amended ties"),
        "Protocol qualification, amended after inspection","E0 multikey-3 diagnostic items.","Small engineering qualification; the original failure remains archived.")
    add("Correcting the reversed eviction order increased the observed E5 Gold-minus-Random confirmation difference.","E5 implementation audit",
        table("A-E5-versions",{"Evicted ranks":"Defective · highest","Split":"confirmation"},"Gold","Random","Δ")+
        table("A-E5-versions",{"Evicted ranks":"Corrected · lowest","Split":"confirmation"},"Gold","Random","Δ"),
        "Descriptive version comparison; corrected primary contrast is Holm-adjusted","Same fixed150 multikey-3 items at 128K.",
        "The correction followed inspection of defective outcomes; these are two executions on the same items.")
    for t,arm in (("qa_1","Document Gold"),("multikey-3","Whole-needle Gold")):
        add(f"The corrected Gold arm on {t} retained position zero in more heads than the complete opening prefix.","RQ3 prefix audit",
            table("A-sink",{"Task":t,"Arm":arm,"Split":"dev"},"Original pos 0 %","Defective pos 0 %","Corrected pos 0 %","Corrected prefix %"),
            "Descriptive head counts",t+" development at 128K.","Each item contributes 36 layers and 32 query heads; heads are repeated measurements.")
    add("Corrected E5 value Gold had 58 wrong confirmation answers, all 58 with the complete target visible in every head.","E5 coverage",
        table("A-E5-coverage",{"Task":"multikey-3","Arm":"snap_gold","Split":"confirm"},
              "Wrong","Fully visible and wrong","Full coverage %"),"Descriptive confirmation diagnostic",
        "Multikey-3 at 128K.","Value coverage alone does not establish coverage of the whole needle.")
    for t,arm in (("qa_1","snap_gold"),("multikey-3","snap_gold_needle")):
        add(f"Corrected Gold missed development answers on {t} despite full visibility of its annotated evidence unit.",
            "RQ3 coverage",table("A-E5-coverage",{"Task":t,"Arm":arm,"Split":"dev"},
                                 "Wrong","Fully visible and wrong","Full coverage %"),
            "Post hoc descriptive diagnostic",t+" at 128K under matched replay.",
            "Access to the span does not measure how much the model used it.")
        add(f"Some of the originally evicted high-ranked content on {t} remained absent after X4 restored the prefix.",
            "Superseded X4 audit",table("A-X4-evictions",{"Task":t,"Measure":"Still absent after X4"},
                                       "Median per head","Max per head","Total slots"),"Retrospective implementation audit",
            t+" at 128K on the defective development parent.","A shared position can contribute to many head/item slots.")
    for name,claim,scope in (("X3 · dense layers","Opening the first two SnapKV layers rescued one answer across the two X3 tasks.",
                             "Single-3 and multikey-2, 50 development items each."),
                            ("X5 · prefix only","Forcing the prefix on SnapKV Original changed no binary scores across the two X5 tasks.",
                             "Single-3 and multikey-3, 50 development items each.")):
        add(claim,name,table("A-controls",{"Check":name},"Value","n"),POST,scope+" 128K matched replay.",
            "Task-specific control; QA-1 was outside this comparison.")
    add("The fixed-position rule required replacement positions only on multivalue and filled every requested cell.",
        "Confirmation split audit",sum((table("A-split",{"Task":t},"Pool","Accepted","Replacements","Missing")
                                      for t in ("multikey-2","multivalue","multikey-3")),[]),
        "Sampling audit","Three primary tasks drawn from their official pools before scoring.",
        "Disjoint fixed positions do not represent a random sample of tasks.")
    from paper_claims import add_diagnostics
    add_diagnostics(add,fig,ledger)
    assert len({r["claim"] for r in output}) == len(output)
    return output


def write(report):
    rows = claims(report)
    with (report/"claims.csv").open("w",newline="") as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",required=True,type=Path)
    a = p.parse_args()
    print(f"Bound {write(a.report)} claims to the numerical ledger.")
