"""Summarize completed development E5 diagnostics against their historical controls."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from os.path import commonprefix
from pathlib import Path
import re

import numpy as np

from classify_native_failures import evidence, UUID
from development_error_details import loaded
from matched_development import ROOT, sha, write_table

TASK = "niah_multikey_3"
SPLIT = "RULER_50_development"
ARMS = ("snap_gold", "snap_gold_needle")
TYPES = ("distractor UUID", "true value prefix", "repeated output", "other")


def classify(text, target, donors):
    text = text.lower().strip()
    if any(m.lower() in donors for m in UUID.findall(text)):
        return TYPES[0]
    first = text.splitlines()[0] if text else ""
    m = re.search(r"[0-9a-f]{4,}(?:-[0-9a-f]+)*", first)
    if m and len(commonprefix([target.lower(), m[0]]).replace("-", "")) >= 4:
        return TYPES[1]
    # Three successive copies of a word, line or character block (>=2 characters),
    # or six copies of a single non-space character. Ignore layout between units.
    if re.search(r"(\S)\1{5,}|(\S(?:[^\n]{0,78}\S))(?:\s*\2){2,}", text):
        return TYPES[2]
    return TYPES[3]


def csvrows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def read_completed(root):
    ids = ["dev-e5needle-20261210a-" + TASK + "-" + a for a in ARMS]
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f, delimiter="\t") if r["run_id"] in ids}
    if not all(r in registry and registry[r]["status"] == "official_scored" for r in ids):
        raise RuntimeError("Both development elements must finish official evaluation first.")
    records = {}
    for arm, rid in zip(ARMS, ids, strict=True):
        folder = root / rid
        cfg = json.loads((folder / "config.json").read_bytes())
        assert cfg["arms"] == [arm] and cfg["split"] == SPLIT and cfg["task"] == TASK
        assert cfg["output"] == str(folder) and sha(folder / "config.json") == registry[rid]["config_sha256"]
        for line in (folder / "retained.sha256").read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            assert sha(folder / name) == digest, name
        with (folder / "items.jsonl").open() as f:
            items = {r["pos"]:r for r in map(json.loads, f)}
        scores = {int(r["subset_position"]):float(r["official_item_score"]) for r in csvrows(folder / "official/item_scores.csv")}
        preds = {int(r["ID"].split("/")[-2]):r["Prediction"] for r in csvrows(folder / "official/submission.csv")}
        audits = {r["subset_position"]:r for r in json.loads((folder / "needle_audit.json").read_bytes())}
        assert set(items) == set(scores) == set(audits) == set(preds) == set(range(50))
        records[arm] = cfg, folder, items, scores, preds, audits
    return records


def summarize(root, out):
    repeat, whole = (r for r in read_completed(root).values())
    prov = {r["run_id"]:r for r in json.loads((ROOT / "results/matched_development/provenance.json").read_bytes())["runs"]}
    controls = {arm:loaded(TASK, arm, root, prov) for arm in ("snap_correct", "snap_random", "snap_gold")}
    old, _, source, _, scores = controls["snap_gold"]
    errors = [p for p in range(50) if scores[p] == 0]
    assert len(errors) == 43
    rows, types, extra_counts, key_pct, sentence_pct = [], [], [], [], []
    for p in range(50):
        prior = old[p]
        ia, ib = repeat[2][p], whole[2][p]
        assert all(x["input_sha256"] == prior["input_sha256"] and x["prompt_sha256"] == prior["prompt_sha256"] for x in (ia,ib))
        row = dict(task=TASK, length=131072, subset_position=p, input_sha256=prior["input_sha256"])
        with np.load(repeat[1] / "visibility" / f"{p:02}.npz") as a, np.load(whole[1] / "visibility" / f"{p:02}.npz") as b:
            ids = a["first_original_position_ids"]
            digest = hashlib.sha256(ids.astype("<i4").tobytes()).hexdigest()
            assert digest == ia["steps"][0]["selection_sha256"]
            row["nested_base_equals_repeat"] = str(b["historical_gold_selection_sha256"]) == digest
            row["repeat_selection_equals_old"] = digest == prior["steps"][0]["selection_sha256"]
            for name, data, item in (("repeat", a, ia), ("whole", b, ib)):
                for span in ("key","value","key_and_value","sentence"):
                    counts = data[span+"_visible_tokens"]
                    assert counts.shape == (len(item["tokens"]), 36, 32) and np.all(counts == counts[0])
                    width = sum(int(np.diff(data[s+"_span"])[0]) for s in (("key","value") if span=="key_and_value" else (span,)))
                    row[name+"_"+span+"_full_pct"] = 100 * float((counts[0] == width).mean())
            extra = b["extra_evictions"]
            extra_counts.append(extra.ravel())
            row.update(extra_median=float(np.median(extra)),extra_max=int(extra.max()),
                       inherited_sentence_reentries=int(b["inherited_sentence_evictions_restored"].sum()))
        sentence_pct.append(row["whole_sentence_full_pct"])
        if p in errors:
            key_pct.append(row["repeat_key_full_pct"])
        row["repeat_tokens_equal"] = prior["tokens"] == ia["tokens"]
        assert row["repeat_tokens_equal"] == repeat[5][p]["prior_gold_tokens_equal"]
        row.update(old_gold_score=scores[p],repeat_score=repeat[3][p],whole_score=whole[3][p])
        rows.append(row)
        donors = evidence(TASK, source[p])["donors"]
        for arm, pred, score in (("Original",controls["snap_correct"][3][p],controls["snap_correct"][4][p]),
                                  ("Gold",controls["snap_gold"][3][p],scores[p]),("Gold-needle",whole[4][p],whole[3][p])):
            if score == 0:
                types.append(dict(task=TASK,length=131072,subset_position=p,arm=arm,
                                  category=classify(pred,source[p]["outputs"][0],donors),prediction=pred[:240]))
    report = dict(split=SPLIT,task=TASK,length=131072,n=50,repeat_tokens_unequal=sum(not r["repeat_tokens_equal"] for r in rows),
                  repeat_selection_unequal=sum(not r["repeat_selection_equals_old"] for r in rows),
                  nested_base_unequal=sum(not r["nested_base_equals_repeat"] for r in rows),
                  historical_gold_errors=len(errors),repeat_key_full_pct_q1_median_q3=np.percentile(key_pct,[25,50,75]).tolist(),
                  whole_sentence_full_pct=float(np.mean(sentence_pct)),extra_evictions_median=float(np.median(np.concatenate(extra_counts))),
                  extra_evictions_max=int(np.max(extra_counts)),whole_score=float(np.mean(list(whole[3].values()))),
                  repeat_score=float(np.mean(list(repeat[3].values()))),paired={},error_types={},runs={})
    for arm, vals in controls.items():
        delta = np.array([whole[3][p] - vals[4][p] for p in range(50)])
        report["paired"][arm] = dict(wins=int((delta>0).sum()),losses=int((delta<0).sum()),ties=int((delta==0).sum()))
    for arm in ("Original","Gold","Gold-needle"):
        c = Counter(r["category"] for r in types if r["arm"] == arm)
        report["error_types"][arm] = {k:c[k] for k in TYPES}
    for c, folder, *_ in (repeat, whole):
        report["runs"][c["run_id"]] = dict(revision=c["code_revision"],config_sha256=sha(folder/"config.json"),
                                           retained_sha256=sha(folder/"retained.sha256"),data_sha256=c["data_sha256"])
    report["historical_controls"] = [prov["dev-matched-20261209a-"+TASK+"-"+arm] for arm in controls]
    out.mkdir(parents=True, exist_ok=False)
    write_table(out/"items.csv",rows)
    write_table(out/"error-types.csv",types)
    (out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summarize(args.runs.resolve(), args.output)
