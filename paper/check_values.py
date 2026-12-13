"""Check every rendered point and interval against its registered ledger cell."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from panel_values import prepare, FIELDS


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def check(repo,build):
    ledger=read(repo/"report/numbers.csv")
    values={r["id"]:float(r["value"]) for r in ledger}
    assert len(values)==len(ledger)
    expected, new = prepare(repo)
    assert read(repo/"paper/panel-numbers.csv") == [{k:str(v) for k,v in r.items()} for r in new]
    registered = {r["id"]:r for r in ledger}
    for entry in read(repo/"paper/panel-numbers.csv"):
        assert registered[entry["id"]] == entry, entry["id"]
    actual=[]
    for path in sorted((build/"figures").glob("*.values.csv")):
        rows=read(path)
        assert rows and all(path.name=="fig_"+r["figure"]+".values.csv" for r in rows)
        actual.extend(rows)
    def key(r):
        return tuple(r[k] for k in FIELDS)
    assert Counter(map(key,actual))==Counter(map(key,expected)),"Missing, extra or altered plotted quantities"
    for r in actual:
        assert float(r["value"])==values[r["id"]],r
    tables=sorted((build/"tables").glob("*.values.csv"))
    names={"elements","experiments","primary","rq3","design","native_full","anchors","e5_versions",
           "composition","oracle_budget","resources","confirmation_sampling"}
    assert {p.name for p in tables}=={"tab_"+name+".values.csv" for name in names}
    for path in tables:
        for r in read(path):
            assert float(r["value"])==values[r["id"]],(path,r)
    native = read(build/"tables/tab_native_full.values.csv")
    assert len(native) == 13*6*6 + 6*6
    for path in (build/"tables").glob("*.tex"):
        fragment = path.read_text().strip()
        assert fragment.startswith(r"\begin{tabular}") and fragment.endswith(r"\end{tabular}"),path
        assert all(token not in fragment for token in (r"\caption",r"\label",r"\textbf",r"\begin{table}")),path
    print(f"Verified {len(actual)} plotted quantities in {len(set(r['figure'] for r in actual))} panels, "
          f"{len(tables)} table ledgers and {len(new)} new source bindings.")
    print("Appendix B: 468 native task scores and 36 macro-averages.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    a=p.parse_args()
    check(a.repo,a.build)
