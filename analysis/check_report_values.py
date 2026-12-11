"""Reconcile independently derived figure series with existing official summaries."""
import math
from report_panels import MK,MV,SINGLE,ARMS,label,task
from report_book import result


def check(book):
    p={(r["asset"],r["panel"],r["category"],r["series"]):float(r["value"]) for r in book.plots}
    def equal(key,x): assert math.isclose(p[key],float(x),abs_tol=1e-8),(key,p[key],x)
    for stage,src in (("Dev","matched_development/primary-frozen.csv"),("Conf","matched_confirmation/primary.csv")):
        for r in result(src):
            for side in ("left","right"):
                a,v=r[side],r[side+"_mean"]
                if r["experiment"]=="E1":
                    equal(("F2","Multikey-2 score",a.removeprefix("snap_").capitalize(),stage),v)
                if r["experiment"]=="E3":
                    equal(("F4","Official score","multikey-3 / "+stage.lower(),"p8" if a=="quest8" else "p16"),v)
                if r["experiment"]=="E2" and stage=="Conf":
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
    for r in result("posthoc/prefix/rq3.csv"):
        for a in ARMS[1:]:
            equal(("F5","Official score",task(r["task"]),label(a)),r[a])
    for r in result("posthoc/prefix/static-versus-refresh.csv"):
        for a in ("snap_correct","quest_frozen","quest8"):
            if r["task"]==MV and a!="snap_correct": continue
            disp="Snap Correct" if a=="snap_correct" else label(a)
            equal(("F3","Selection frequency",task(r["task"]),disp),r[a])
    assert len([r for r in book.plots if r["asset"]=="F1"])==36+78
