"""Bind the manuscript diagnostics to certified development and confirmation measurements."""
import argparse
import csv
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def new_numbers(repo):
    output=[]
    def number(ident,meaning,value,n,protocol,source,unit):
        revision=subprocess.check_output(["git","-C",str(repo),"log","-1","--format=%H","--",source],text=True).strip()
        output.append(dict(id=ident,meaning=meaning,value=value,n=n,dataset="RULER_50 development",
                           protocol=protocol,unit=unit,source_file=source,source_commit=revision,asset="Paper diagnostics"))
    source="results/failure_analysis/counts.csv"
    for method,key in (("Random KV Drop","random"),("StreamingLLM postprefill","streaming")):
        r,=[r for r in read(repo/source) if (r["task"],r["length"],r["method"])==("niah_multikey_2","131072",method)]
        for c in ("distractor_key_value","errors"):
            number("N-"+key+"-"+c,method+" multikey-2 | "+c,r[c],r["n"],"native",source,"items")
    source="results/matched_development/error-details/e3-paired-items.csv"
    wins=[r for r in read(repo/source) if float(r["p8_official_score"])>float(r["p16_official_score"])]
    n=len(wins)
    number("N-e3-wins","E3 p8-only wins",n,50,"matched replay",source,"items")
    src="results/matched_development/error-details/e3-associations.csv"
    r,=[r for r in read(repo/src) if r["metric"]=="first_exposure"]
    lower=sum(float(r["p8_first_exposure"])<float(r["p16_first_exposure"]) for r in wins)
    assert lower==int(r["lower_in_wins"])
    number("N-e3-lower","E3 lower first-replay distractor exposure in p8-only wins",lower,n,"matched replay",src,"items")
    return output


def add_diagnostics(add,fig,ledger):
    status="Post hoc descriptive, outside Holm-5"
    for task in ("single-3","multikey-2","multikey-3","multivalue"):
        ids=fig("F3","Selection frequency",task,"Quest dynamic","Quest frozen","Snap Correct")
        dynamic,frozen,snap=(float(ledger[k]["value"]) for k in ids)
        relation="above" if frozen>snap else "below" if frozen<snap else "level with"
        add(f"Freezing Quest reduced its {task} score from {dynamic:g} to {frozen:g}, {relation} SnapKV at {snap:g}.","X1",ids,status,
            "Original 50 development items at 128K under matched replay.","Freezing is a within-Quest intervention. SnapKV also differs in scoring and selection unit.")
    add("All 19 p8-only wins had lower distractor exposure at first replay for p8 than p16.","E3 associations",
        ["N-e3-lower","N-e3-wins"],status,"Multikey-3 development, conditional on winning only with 8-token pages.",
        "Outcome-selected subset; exposure alone cannot explain the wins.")
    for method,key in (("Random KV Drop","random"),("StreamingLLM","streaming")):
        ids=["N-"+key+"-"+k for k in ("distractor_key_value","errors")]
        count,total=(ledger[k]["value"] for k in ids)
        add(f"{method} returned another key's value on {count} of {total} native multikey-2 errors.","Native error audit",ids,
            "Descriptive native reproduction","RULER_50 at 128K.","Error form is classified from the retained decoded prediction.")
    points={(r["panel"],r["row"],r["role"]):r["id"] for r in read(ROOT/"results/paper/figure-values.csv") if r["figure"]=="rq2_timing"}
    for name,clock in (("Per-step","per-step selection, own emission"),("Frozen · both emitted","frozen selection, both emitted, own emission"),
                       ("Frozen · missed","frozen misses, paired per-step emission")):
        ids=[points["emission",name,k] for k in ("value","low","high","n")]
        mid,q1,q3,n=(float(ledger[k]["value"]) for k in ids)
        add(f"At {clock}, the complete value was visible in a median {mid:.2f}% of sparse heads [Q1 {q1:.2f}, Q3 {q3:.2f}] across {n:g} values.",
            "E2 emission clock",ids,"Descriptive development diagnostic","Multivalue at 128K, observed generation offsets.",
            "Values are nested in items. One frozen miss was beyond the observed generation.")
    metric_names={"distractor_fraction":"fraction of filler in distractor key/value tokens",
                  "complete_sentences":"complete distractor sentences per head","complete_values":"complete distractor values per head",
                  "mean_run":"mean consecutive filler run length","distinct_documents":"number of non-gold documents touched per head",
                  "bm25_top5_fraction":"fraction of filler in the five top-ranked BM25 documents"}
    rqs=read(ROOT/"results/gold_evidence/composition/paired.csv")
    for i,r in enumerate(rqs,1):
        if r["stat"]!="summary": continue
        ids=[f"A1-p{i:04d}-{j}" for j in range(3,9)]
        mid,lo,hi,case,other,p=(float(ledger[k]["value"]) for k in ids)
        task="multikey-3" if r["task"]=="niah_multikey_3" else "QA-1"
        measure=metric_names[r["measure"]]
        add(f"On {task}, the median paired difference in {measure} was {mid:.4g} [95% CI {lo:.4g}, {hi:.4g}].",
            "A1 composition",ids,"Descriptive paired bootstrap and exact two-sided unadjusted rank-sum",
            f"Snap+Gold+prefix minus G+Random. Random-only wins versus other items had medians {case:.4g} and {other:.4g} (p={p:.3f}).",
            "Heads repeat within items. Mask composition measures access; attention use and causality are unresolved.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    rows=new_numbers(a.repo)
    with a.out.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
