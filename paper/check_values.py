"""Check every rendered point and interval against its registered ledger cell."""
import argparse
import csv
from collections import Counter
from pathlib import Path


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def check(repo,build):
    ledger=read(repo/"report/numbers.csv")
    values={r["id"]:float(r["value"]) for r in ledger}
    assert len(values)==len(ledger)
    expected=read(repo/"results/paper/figure-values.csv")
    actual=[]
    for path in sorted((build/"figures").glob("*.values.csv")):
        rows=read(path)
        assert rows and all(path.name=="fig_"+r["figure"]+".values.csv" for r in rows)
        actual.extend(rows)
    def key(r):
        return tuple(r[k] for k in ("figure","panel","row","series","role","value","id"))
    assert Counter(map(key,actual))==Counter(map(key,expected)),"Missing, extra or altered plotted quantities"
    for r in actual:
        assert float(r["value"])==values[r["id"]],r
    tables=sorted((build/"tables").glob("*.values.csv"))
    names={"elements","experiments","primary","rq3","design","native_full","anchors","e5_versions",
           "composition","oracle_budget","resources","controls","confirmation_sampling"}
    assert {p.name for p in tables}=={"tab_"+name+".values.csv" for name in names}
    for path in tables:
        for r in read(path):
            assert float(r["value"])==values[r["id"]],(path,r)
    print(f"Verified {len(actual)} plotted quantities in {len(set(r['figure'] for r in actual))} figures.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    a=p.parse_args()
    check(a.repo,a.build)
