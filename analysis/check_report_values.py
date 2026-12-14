"""Reconcile independently derived figure series with existing official summaries."""
import math
from report_panels import MK,MV,SINGLE,ARMS,label,task
from report_book import result
from report_inputs import CORRECTION, FINAL_PREFIX


def check(book):
    p={(r["asset"],r["panel"],r["category"],r["series"]):float(r["value"]) for r in book.plots}
    f3 = [r for r in book.numbers if r["asset"] == "F3"]
    assert len(f3) == 27 and all((r["n"],r["dataset"],r["protocol"]) == (50,"RULER_50 development","matched replay") for r in f3)
    def equal(key,x): assert math.isclose(p[key],float(x),abs_tol=1e-8),(key,p[key],x)
    for stage,src in (("Dev",CORRECTION+"primary/development/primary.csv"),("Conf",CORRECTION+"primary/confirmation/primary.csv")):
        for r in result(src):
            for side in ("left","right"):
                a,v=r[side],r[side+"_mean"]
                if r["experiment"]=="E1":
                    equal(("F2","Multikey-2 score",a.removeprefix("snap_").capitalize(),stage),v)
                if r["experiment"]=="E3":
                    equal(("F4","Official score","multikey-3 / "+stage.lower(),"p8" if a=="quest8" else "p16"),v)
                if r["experiment"]=="E2" and stage=="Dev":
                    equal(("F3","Selection frequency","multivalue",label(a)),v)
    for arm in ("Correct","Blind","Mismatched"):
        for stage,n in (("Dev",50),("Conf",150)):
            key=("F2","Multikey-2 score",arm,stage)
            assert sum(v for (f,s,c,a),v in p.items() if (f,s,c)==("F2","Error composition",stage+" "+arm))==round(n*(1-p[key]/100))
    for r in result("matched_development/arms.csv"):
        t,a=r["task"],r["arm"]
        if t in (SINGLE,MK) and a in ("quest8","quest16"):
            for pane,val in (("Official score",float(r["official_score"])),("Distractor exposure",100*float(r["step_mean_distractor_fraction_of_visible_prompt"]))):
                equal(("F4",pane,task(t)+" / dev","p8" if a=="quest8" else "p16"),val)
    names=dict(zip(("Original","Snap+Gold (corrected)","G+Random","G-only"),map(label,ARMS),strict=True))
    pairs=result(CORRECTION+"diagnostics/rq3-paired.csv")
    from report_inputs import csvread
    display=csvread(book.data/"T-exploratory.csv")
    for r in pairs:
        t=task(r["task"])
        a,b=(names[r[k]] for k in ("left","right"))
        equal(("F5","Official score",t,a),r["left_mean"])
        equal(("F5","Official score",t,b),r["right_mean"])
        # The exploratory sheet gives the later arm first.
        entry,=(v for v in display if (v["Task"],v["Left"],v["Right"])==(t,b,a))
        for src,col in (("wins","L"),("losses","W"),("ties","T"),("mcnemar_exact_p","Exact p")):
            assert float(entry[col])==float(r[src])
    for r in result("gold_evidence/final-prefix/paired.csv"):
        t, a, b = task(r["task"]), label(FINAL_PREFIX), label(r["right"])
        equal(("F5","Official score",t,a),r["left_mean"])
        entry, = [v for v in display if (v["Task"],v["Left"],v["Right"]) == (t,a,b)]
        for field,col in (("wins","W"),("losses","L"),("ties","T"),("mcnemar_exact_p","Exact p")):
            assert float(entry[col])==float(r[field])
    for r in result("posthoc/prefix/static-versus-refresh.csv"):
        for a in ("snap_correct","quest_frozen","quest8"):
            disp="Snap Correct" if a=="snap_correct" else label(a)
            equal(("F3","Selection frequency",task(r["task"]),disp),r[a])
    assert len([r for r in book.plots if r["asset"]=="F1"])==36+78


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    from types import SimpleNamespace
    from report_inputs import ROOT, csvread
    from report_book import Book
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,default=ROOT/"exhibits")
    report=p.parse_args().report.resolve()
    numbers=csvread(report/"numbers.csv")
    check(SimpleNamespace(plots=csvread(report/"data/figure-data.csv"),numbers=[
        dict(r,n=int(r["n"]) if r["n"].isdigit() else r["n"]) for r in numbers],data=report/"data"))
    book=Book(report,None)
    book.tables=csvread(book.data/"tables.csv")
    book.verify()
    print(f"Verified matched comparisons and {len(numbers)} ledger entries.")
