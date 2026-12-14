"""Append paper-only measurement bindings while preserving the existing audit CSVs."""
import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def supplement():
    rows=[]
    for name in ("claim-numbers.csv","numbers.csv","table-numbers.csv"):
        path=ROOT/"results/paper"/name
        with path.open(newline="") as stream:
            rows.extend(csv.DictReader(stream))
    with (ROOT/"paper/panel-numbers.csv").open(newline="") as stream:
        rows.extend(csv.DictReader(stream))
    with (ROOT/"results/posthoc/report-v16/bindings/numbers.csv").open(newline="") as stream:
        rows.extend(csv.DictReader(stream))
    return rows


def extend(report):
    path=report/"numbers.csv"
    with path.open(newline="") as stream:
        reader=csv.DictReader(stream)
        fields=reader.fieldnames
        data=list(reader)
    extra=supplement()
    ids={r["id"] for r in extra}
    assert len(ids)==len(extra) and all(not k.startswith("M") for k in ids)
    base=[r for r in data if r["id"].startswith("M")]
    with path.open("w",newline="") as stream:
        w=csv.DictWriter(stream,fields,lineterminator="\n")
        w.writeheader()
        w.writerows(base+extra)


def publish(report):
    from build_claims import write
    from report_book import Book
    from report_inputs import csvread

    extend(report)
    book=Book(report,None)
    book.tables=csvread(book.data/"tables.csv")
    book.verify()
    print(f"Bound {write(report)} claims to {len(csvread(report/'numbers.csv'))} verified entries.")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,required=True)
    publish(parser.parse_args().report)
