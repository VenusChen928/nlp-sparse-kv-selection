"""Append paper-only measurement bindings while preserving the existing audit CSVs."""
import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def supplement():
    rows=[]
    for path in sorted((ROOT/"results/paper").glob("*numbers.csv")):
        with path.open(newline="") as stream:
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
