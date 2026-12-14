"""Register the report-v16 cells and trace every baseline panel value to its CSV row."""
import argparse
import json
import subprocess
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from report_inputs import CONF, DEV, csvread, dumpcsv
from report_v16_sources import dumpjson, sha, version

BASE = "results/ruler_baselines/"
MATCHED = "results/matched_development/mechanisms.json"
COUNTS = "results/failure_analysis/counts.csv"
DERIVED = "results/posthoc/report-v16/"
HISTORICAL = "results/paper/figure-values.csv"
F1 = "exhibits/data/figure-data.csv"
LENGTH = BASE+"scores_by_length.csv"
TASK = BASE+"scores_by_task_length.csv"
STREAM = "StreamingLLM postprefill"
METHODS = ("FullKV", "Random KV Drop", STREAM, "SnapKV", "Quest p8", "Quest p16")


def label(method):
    return method.removesuffix(" postprefill").replace("Quest p", "Quest-")


@lru_cache(None)
def revision(repo, path):
    rev = subprocess.check_output(["git", "-C", str(repo), "log", "-1", "--format=%H", "--", path], text=True).strip()
    if not rev:
        raise ValueError(f"Missing source revision for {path}")
    return rev


class Bindings:
    def __init__(self, repo):
        self.repo = repo
        self.original = {r["id"]:r for r in csvread(repo/"exhibits/numbers.csv")}
        self.audit, self.new = [], []
        self.files = set()

    def csv(self, path):
        self.files.add(path)
        return enumerate(csvread(self.repo/path), 2)

    def record(self, part, meaning, v, n, split, protocol, unit, path, row, ident, expected=None, *, reuse=False):
        self.files.add(path)
        value = str(v)
        status = "—" if expected is None else "matches" if Decimal(value)==Decimal(str(expected)) else "DIFFERS"
        self.audit.append(dict(part=part, meaning=meaning, value=value, n=n, split=split, protocol=protocol,
                               source_file=path, source_row=row, ledger_id=ident, expected=expected, check=status))
        if reuse:
            orig = self.original[ident]
            assert orig["source_file"] == path and Decimal(orig["value"]) == Decimal(value), ident
        else:
            self.new.append(dict(id=ident, meaning=meaning, value=value, n=n, dataset=split, protocol=protocol,
                                 unit=unit, source_file=path, source_commit=revision(self.repo,path),
                                 asset="Report v16"))


def baselines(book, out):
    existing = {(r["panel"],r["row"],r["series"]):r["id"] for _,r in book.csv(HISTORICAL)
                if r["figure"]=="native" and r["role"]=="value"}
    original = {(r["category"],r["series"]):r for _,r in book.csv(F1)
                if (r["asset"],r["panel"]) == ("F1","128K task grid")}
    supplement, plotted = [], []
    profiles, row_numbers = {}, {}
    expected_macro = {"FullKV": ("92.9208","84.4254"), "SnapKV": ("92.6462","59.3285"),
                      "Quest p8": ("92.8177","79.9462"), "Quest p16": ("92.7823","75.1054")}
    for i,r in book.csv(LENGTH):
        m, length = r["method"], int(r["context_length"])
        assert m in METHODS
        k = f"{length//1024}K"
        ident = existing["macro",k,m]
        value = r["macro_mean_ruler_score"]
        assert Decimal(book.original[ident]["value"]) == Decimal(value)
        profiles[m,length] = Decimal(value)
        row_numbers[m,length] = i
        plotted.append(dict(panel="native_length", category=k, method=m, value=value, id=ident,
                            source_file=LENGTH, source_row=i))
        if length in (4096,131072):
            expected = expected_macro.get(m,(None,None))[int(length==131072)]
            book.record("3", f"{label(m)}, {k} macro-average", value, r["n"], DEV, "baseline protocol",
                        "RULER points", LENGTH, f"line {i}, macro_mean_ruler_score", ident, expected, reuse=True)
    lengths = sorted(k for m,k in profiles if m==STREAM)
    deltas = {k:profiles[STREAM,k]-profiles["Random KV Drop",k] for k in lengths}
    peak, = [k for k in lengths if deltas[k] == max(deltas.values())]
    lines = ", ".join(str(row_numbers[m,k]) for m in ("Random KV Drop",STREAM) for k in lengths)
    source = "lines "+lines+", macro_mean_ruler_score, paired by context_length"
    book.record("3", "Maximum StreamingLLM minus Random KV Drop", deltas[peak], len(lengths), DEV,
                "baseline protocol","RULER points", LENGTH, source, "V16-max-stream-minus-random", "4.2")
    book.record("3", "Context length at maximum difference", peak, len(lengths), DEV, "baseline protocol",
                "tokens", LENGTH, source, "V16-max-stream-minus-random-length")

    tasks = ("niah_single_3", "niah_multikey_2", "niah_multikey_3", "niah_multivalue")
    expected = {"FullKV": (100,96,100,100), "SnapKV": (4,30,4,77),
                "Quest p8": (100,94,48,100), "Quest p16": (100,92,8,97)}
    for i,r in book.csv(TASK):
        if r["context_length"] != "131072":
            continue
        m, task, value = r["method"], r["task"], r["ruler_score"]
        cat = task[5:].replace("_","-") if task.startswith("niah_") else task
        record = original[cat,m]
        assert Decimal(value) == Decimal(record["value"])
        ident = record["id"]
        prior = existing.get(("tasks",cat,m))
        if prior is None:
            supplement.append(dict(figure="native",panel="tasks",row=cat,series=m,role="value",value=value,id=ident))
        else:
            assert prior == ident
        plotted.append(dict(panel="native_heatmap",category=cat,method=m,value=value,id=ident,source_file=TASK,source_row=i))
        target = task in tasks and m in expected
        if target or (task=="fwe" and m in METHODS[:4]):
            book.record("3", f"{label(m)}, {cat}, 128K", value, r["n"], DEV, "baseline protocol", "RULER points",
                        TASK, f"line {i}, ruler_score", ident, expected[m][tasks.index(task)] if target else None, reuse=True)
    assert len(plotted) == 6*6+13*6 and len({(r["panel"],r["category"],r["method"]) for r in plotted})==len(plotted)
    dumpcsv(out/"figure-values.csv", supplement)
    dumpcsv(out/"figure-sources.csv", plotted)


def errors_and_budget(book):
    specs = {
        ("niah_multikey_2","Random KV Drop"): ("N-random", (50,47,None)),
        ("niah_multikey_2",STREAM): ("N-streaming", (50,46,None)),
        ("niah_multikey_2","SnapKV"): ("N-snapkv-mk2",(35,0,29)),
        ("niah_multikey_3","SnapKV"): ("N-snapkv-mk3",(None,None,48)),
        ("niah_multikey_3","Quest p8"): ("N-questp8-mk3",(None,None,26)),
        ("niah_multikey_3","Quest p16"): ("N-questp16-mk3",(None,None,46))}
    for i,r in book.csv(COUNTS):
        key = r["task"],r["method"]
        if r["length"]!="131072" or key not in specs:
            continue
        prefix, expectations = specs[key]
        for field, suffix, expected in zip(("errors","distractor_key_value","value_absent_from_context"),
                                           ("errors","distractor_key_value","value_absent"),expectations,strict=True):
            if expected is None and not (field=="errors" and key[0]=="niah_multikey_3"):
                continue
            book.record("3",f"{label(key[1])}, {key[0]}, {field}",r[field],r["n"],DEV,"baseline protocol","items",
                        COUNTS,f"line {i}, {field}",prefix+"-"+suffix,expected,reuse=prefix in ("N-random","N-streaming"))
    data = json.loads((book.repo/MATCHED).read_bytes())["cost_and_budget"]
    widths = ("min_prompt","max_prompt","max_underfill")
    for i,r in enumerate(data):
        if r["task"]=="niah_multikey_3" and r["arm"] in ("quest8","quest16"):
            source = ("sparse_prompt_range[0]","sparse_prompt_range[1]","max_underfill")
            for field,v,k,e in zip(widths, [*r["sparse_prompt_range"], r["max_underfill"]],source,(1905,1920,15),strict=True):
                book.record("3",f"multikey-3, {r['arm']}, {field}",v,50,DEV,"matched replay","positions",MATCHED,
                            f"cost_and_budget[{i}].{k}",f"V16-dev-{r['arm']}-{field}",e)
    path = DERIVED+"confirmation-budget.csv"
    for i,r in book.csv(path):
        for k in widths:
            book.record("3",f"multikey-3, {r['arm']}, {k}",r[k],r["n"],CONF,"matched replay","positions",path,
                        f"line {i}, {k}",f"V16-conf-{r['arm']}-{k}")


def exploratory(book):
    path = DERIVED+"paired.csv"
    for i,r in book.csv(path):
        for k in ("n","left_mean","right_mean","wins","losses","ties","delta_points","ci95_low","ci95_high","raw_p"):
            partial = r["task"]=="niah_multivalue"
            expected = {"left_mean":37,"right_mean":77.5}.get(k) if partial else None
            unit = "items" if k in ("n","wins","losses","ties") else "probability" if k=="raw_p" else "RULER points"
            book.record("4b" if partial else "4a",f"{r['task']}, {r['left']} minus {r['right']}, {k}",
                        r[k],r["n"],DEV,"matched replay",unit,path,f"line {i}, {k}",f"V16-{r['left']}-{k}",expected)
    path = DERIVED+"baseline-inventory.json"
    logs = json.loads((book.repo/path).read_bytes())
    book.record("4c","Baseline runs with retained per-head or per-step evidence visibility",
                sum(bool(r["evidence_visibility_fields"]) for r in logs),len(logs),DEV,"baseline protocol","runs",path,
                "[0..5].evidence_visibility_fields and other_sidecars","V16-baseline-visibility-runs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    book = Bindings(repo)
    baselines(book,out)
    errors_and_budget(book)
    exploratory(book)
    assert len({r["ledger_id"] for r in book.audit}) == len(book.audit)
    dumpcsv(out/"observations.csv",book.audit)
    dumpcsv(out/"numbers.csv",book.new)
    paths = {f:dict(sha256=sha(repo/f),commit=revision(repo,f)) for f in sorted(book.files)}
    outputs = {}
    for name in ("figure-values.csv","figure-sources.csv","observations.csv","numbers.csv"):
        files = [F1,HISTORICAL,TASK] if name=="figure-values.csv" else [F1,HISTORICAL,TASK,LENGTH] if name=="figure-sources.csv" else list(paths)
        outputs[name] = dict(sources=files,sha256=sha(out/name),seed=None)
    dumpjson(out/"provenance.json",dict(commit=version(repo),seed=None,outputs=outputs,source_files=paths,
             rows="CSV lines count the header as line 1. JSON arrays use zero-based indices.",
             paired_analysis="../provenance.json"))
    print(f"Bound {len(book.audit)} observations, including {len(book.new)} new ledger IDs.")


if __name__=="__main__":
    main()
