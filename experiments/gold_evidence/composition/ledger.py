"""Assign reproducible measurement IDs to the published composition CSV cells."""
import csv
from pathlib import Path


def measurements(repo):
    root = Path("results/gold_evidence/composition")
    fields = {
        "items": ("official_item_score","distractor_fraction","complete_sentences","complete_values",
                  "distinct_documents","bm25_top5_fraction","mean_run"),
        "summary": ("n","median","q1","q3"),
        "paired": ("difference","random_only_win","median","ci_low","ci_high",
                   "random_win_median","others_median","exact_p"),
    }
    for name, columns in fields.items():
        source = root/(name+".csv")
        with (repo/source).open() as stream:
            for row_no, row in enumerate(csv.DictReader(stream),1):
                key = " / ".join(row[k] for k in ("task","arm","measure","stat","pos") if row.get(k))
                for i, col in enumerate(columns,1):
                    if not row.get(col):
                        continue
                    yield dict(id=f"A1-{name[0]}{row_no:04d}-{i}", meaning=f"{key} | {col}",
                               value=row[col], n=1 if name=="items" or row.get("stat")=="item" else 50,
                               dataset="RULER_50 development",protocol="matched replay",
                               unit=row.get("measure") or col,source_file=str(source),asset="A1 composition")
