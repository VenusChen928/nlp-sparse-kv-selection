"""Build and verify the CPU report data, figure inputs and number ledger."""
import argparse
from pathlib import Path

from report_inputs import ROOT, Inputs, audit_exchange
from report_book import Book, rel, result
from report_inputs import DEV, CONF, REPLAY, NATIVE, CORRECTION, QA_CERTIFICATES, qa1_filler_ranges
from report_panels import panels, pair_tables, cases
from report_tables import appendices, resources, family_tables
from check_report_values import check
from verify_ruler_baselines import verify as verify_native


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--defer-paper-bindings",action="store_true",
                   help="Let the audit renderer verify its original ledger before adding the paper exhibits.")
    a=p.parse_args()
    verify_native()
    data=Inputs(a.runs.resolve())
    book=Book(a.output.resolve(),data)
    audit,_=audit_exchange(data)
    for job,args in [(panels,(book,data)),(pair_tables,(book,data)),(resources,(book,)),
                     (family_tables,(book,)),(appendices,(book,data,audit)),(cases,(book,data))]:
        print(job.__name__,flush=True)
        job(*args)
    native="ruler_baselines/scores_by_task_length.csv"
    for r in result(native):
        book.reference(f"{r['task']} / {r['context_length']} / {r['method']} / official score",float(r["ruler_score"]),
                       int(r["n"]),DEV,NATIVE,rel(native),"official score")
    for split,stage in ((DEV,"development"),(CONF,"confirmation")):
        src=CORRECTION+"primary/"+stage+"/primary.csv"
        for r in result(src):
            for side in ("left","right"):
                book.reference(f"{r['experiment']} / {r['task']} / {r[side]} / official score",float(r[side+"_mean"]),
                               int(r["n"]),split,REPLAY,rel(src),"official score")
    accounting=CORRECTION+"slurm-accounting.csv"
    jobs=result(accounting)
    seconds=sum(int(r["elapsed_seconds"]) for r in jobs)
    scores=CORRECTION+"diagnostics/arm-scores.csv"
    n=sum(int(r["n"]) for r in result(scores))
    for meaning,value,unit,source in (("Completed elements",len(jobs),"H100 elements",accounting),
                                      ("Scored generations",n,"generations",scores),
                                      ("Allocated GPU time",seconds,"H100-seconds",accounting),
                                      ("Allocated GPU time",seconds/3600,"H100-hours",accounting)):
        book.reference("E5 correction / "+meaning,value,n,DEV+" + "+CONF,REPLAY,rel(source),unit)
    final = "gold_evidence/final-prefix/"
    for r in result(final+"arm-scores.csv"):
        for field,unit in (("head_observations","item/layer/head observations"),("full_gold_heads","complete gold heads"),
                           ("full_prefix_heads","complete prefix heads"),("prompt_tokens_per_head","prompt tokens"),
                           ("full_gold_and_wrong","wrong items")):
            book.reference(f"Final prefix / {r['task']} / {field}",int(r[field]),int(r["n"]),DEV,REPLAY,
                           rel(final+"arm-scores.csv"),unit)
    accounting = final+"slurm-accounting.csv"
    seconds = sum(int(r["elapsed_seconds"]) for r in result(accounting))
    book.reference("Final prefix / allocated H100-hours",seconds/3600,100,DEV,REPLAY,rel(accounting),"H100-hours")
    for pool, bounds in qa1_filler_ranges().items():
        for endpoint, value in zip(("minimum","maximum"),bounds,strict=True):
            book.reference(f"QA-1 filler pool / {pool} / {endpoint}",value,50,DEV,REPLAY,QA_CERTIFICATES,"eligible positions")
    check(book)
    book.finish()
    if not a.defer_paper_bindings:
        from paper_ledger import publish
        publish(book.out)
    print(f"Verified {len(book.numbers)} ledger entries across displays and reference lookups.",flush=True)


if __name__=="__main__":
    main()
