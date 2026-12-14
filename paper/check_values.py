"""Check every rendered point and interval against its registered ledger cell."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from panel_values import prepare, task_name, FIELDS


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def check(repo,build):
    ledger=read(repo/"exhibits/numbers.csv")
    values={r["id"]:float(r["value"]) for r in ledger}
    assert len(values)==len(ledger)
    expected, new = prepare(repo)
    assert read(repo/"paper/panel-numbers.csv") == [{k:str(v) for k,v in r.items()} for r in new]
    registered = {r["id"]:r for r in ledger}
    for entry in read(repo/"paper/panel-numbers.csv"):
        assert registered[entry["id"]] == entry, entry["id"]
    v16 = repo/"results/posthoc/report-v16/bindings"
    audit = read(v16/"observations.csv")
    for entry in read(v16/"numbers.csv"):
        assert registered[entry["id"]] == entry, entry["id"]
    for entry in audit:
        assert values[entry["ledger_id"]] == float(entry["value"]), entry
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
    originals = {}
    for entry in read(v16/"figure-sources.csv"):
        path = entry["source_file"]
        if path not in originals:
            originals[path] = read(repo/path)
        source = originals[path][int(entry["source_row"])-2]
        if entry["panel"]=="native_heatmap":
            assert source["context_length"]=="131072",entry
            assert task_name(source["task"]).casefold()==entry["category"].replace("_","-").casefold(),entry
            col = "ruler_score"
        else:
            assert entry["category"]==f"{int(source['context_length'])//1024}K",entry
            col = "macro_mean_ruler_score"
        assert source["method"] == entry["method"] and float(source[col]) == values[entry["id"]],entry
    plotted = [(r["id"],float(r["value"])) for r in actual if r["figure"] in ("native_heatmap","native_length")]
    assert len(plotted)==114
    assert Counter(plotted)==Counter((r["id"],float(r["value"])) for r in read(v16/"figure-sources.csv"))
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
          f"{len(tables)} table ledgers and {len(new)} v2 panel bindings.")
    print("Table 4 (Appendix A): 468 native task scores and 36 macro-averages.")
    print(f"Report v16: {len(audit)} ledger-bound observations and {len(plotted)} Figure 1 source rows verified.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    a=p.parse_args()
    check(a.repo,a.build)
