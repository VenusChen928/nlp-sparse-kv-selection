"""Check the compact submission on CPU without Git, model weights or raw prompts."""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from layout import source_path
from build_claims import claims
from matched_development import paired
from primary_tests import PRIMARY, holm, sign_permutation
from report_book import Book
from report_inputs import ROOT, csvread
from verify_ruler_baselines import verify as verify_native
from verify_run_configs import ALIGNMENT, ALIGNMENT_ORIGINAL, verify as verify_configs


# The ledger pins the original audit. Verify its relocated public edition separately.
AUDIT_ORIGINAL = "2a92ae35c6cde2b01b9e3b7e144c4d30b6f61ebb85dab453a38a5010e132f008"
AUDIT_CURRENT = "66a8b831da306a9dc9bfab708fe2658d59c4d85bb05583330ab3b24d50825681"


def group_items():
    groups = defaultdict(dict)
    for r in csvread(ROOT/"results/scoring/paired-items.csv"):
        key = r["stage"],r["task"],r["arm"]
        p = int(r["subset_position"])
        assert p not in groups[key]
        groups[key][p] = dict(source_index=int(r["source_index"]), input_sha256=r["input_sha256"],
                              prompt_sha256=r["prompt_sha256"], official_score=float(r["official_score"]))
    for (stage,_,_), rows in groups.items():
        assert set(rows)==set(range(50 if stage=="development" else 150))
    return groups


def check_primary(groups):
    for stage in ("development","confirmation"):
        primary = ROOT/"results/gold_evidence/correction/primary"/stage/"primary.csv"
        rows = csvread(primary)
        ps = []
        for (exp,t,a,b),r in zip(PRIMARY,rows,strict=True):
            assert (r["stage"],r["experiment"],r["task"],r["left"],r["right"]) == (stage,exp,t,a,b)
            binary = t != "niah_multivalue"
            left,right = groups[stage,t,a],groups[stage,t,b]
            stats = paired(left,right,binary)
            p = stats.pop("mcnemar_exact_p")
            if not binary:
                delta = [left[i]["official_score"]-right[i]["official_score"] for i in sorted(left)]
                p = sign_permutation(np.array(delta))
            assert all(float(r[k])==v for k,v in dict(stats,p=p).items()), (stage,t,a,b)
            ps.append(p)
        assert [float(r["p_holm"]) for r in rows] == list(holm(ps))


def check_exploratory(groups):
    labels = {"Original":"snap_correct","Quest frozen":"quest_frozen","Quest dynamic":"quest8",
              "Gold + Random":"snap_g_random","Gold only":"snap_g_only","Snap + Gold + prefix":"snap_gold_corrected_prefix"}
    names = {"single-3":"niah_single_3","multikey-2":"niah_multikey_2","multikey-3":"niah_multikey_3","qa_1":"qa_1"}
    rows = csvread(ROOT/"exhibits/data/T-exploratory.csv")
    for r in rows:
        task = names[r["Task"]]
        labels["Snap + Gold (corrected)"] = "snap_gold" if task=="qa_1" else "snap_gold_needle"
        pair = [groups["development",task,labels[r[k]]] for k in ("Left","Right")]
        s = paired(*pair,binary=True)
        for k, col in (("left_mean","Left score"),("right_mean","Right score"),("wins","W"),("losses","L"),
                       ("ties","T"),("delta_points","Δ"),("mcnemar_exact_p","Exact p")):
            assert s[k] == float(r[col]), (r,k)
    return len(rows)


def verify():
    report = ROOT/"exhibits"
    n_configs = verify_configs(ROOT)
    print(f"Verified {n_configs} redacted run configurations against the registry and digest table.")
    verify_native()
    groups = group_items()
    check_primary(groups)
    n_pairs = check_exploratory(groups)
    book = Book(report,None)
    book.tables = csvread(book.data/"tables.csv")
    book.verify()
    assert csvread(report/"claims.csv")==claims(report)
    with (ROOT/"exhibits/data/source-digests.csv").open() as f:
        for r in csv.DictReader(f):
            if r["source_file"].startswith("artifacts/"):
                continue
            if r["source_file"] == ALIGNMENT:
                # verify_configs checks the exact public replacement of this source.
                if r["sha256"] != ALIGNMENT_ORIGINAL:
                    raise ValueError("Unexpected alignment source digest")
                continue
            path = source_path(r["source_file"])
            expected = r["sha256"]
            if path == ROOT / "docs/design/KV_SELECTION_AUDIT.md":
                if expected != AUDIT_ORIGINAL:
                    raise ValueError("Unexpected audit source digest")
                expected = AUDIT_CURRENT
            with path.open("rb") as stream:
                assert hashlib.file_digest(stream,"sha256").hexdigest()==expected, r["source_file"]
    print(f"Verified two five-test families, {n_pairs} exploratory pairs, all {len(csvread(report/'numbers.csv'))} ledger entries and {len(claims(report))} claims.")


if __name__=="__main__":
    verify()
