"""Build and verify the CPU report data, figure inputs and number ledger."""
import argparse
from pathlib import Path

from report_inputs import ROOT, Inputs, audit_exchange
from report_book import Book, rel, result
from report_inputs import DEV, CONF, REPLAY, NATIVE
from report_panels import panels, pair_tables, cases
from report_tables import appendices, resources, family_tables
from check_report_values import check
from verify_ruler_baselines import verify as verify_native


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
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
    for split,src in ((DEV,"matched_development/primary-frozen.csv"),(CONF,"matched_confirmation/primary.csv")):
        for r in result(src):
            for side in ("left","right"):
                book.reference(f"{r['experiment']} / {r['task']} / {r[side]} / official score",float(r[side+"_mean"]),
                               int(r["n"]),split,REPLAY,rel(src),"official score")
    check(book)
    book.finish()
    print(f"Verified {len(book.numbers)} ledger entries across displays and reference lookups.",flush=True)


if __name__=="__main__":
    main()
