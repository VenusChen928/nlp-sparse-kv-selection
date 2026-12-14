"""Bind numeric parameters embedded in text columns of the audit tables."""
import argparse
import csv
import re
import subprocess
from pathlib import Path

TOKEN=re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")


def entries(repo):
    for sheet,columns in (("A-split",("Desired offsets","Fallback order")),
                          ("T1-resources",("Visible / head / step","Prompt KV GiB"))):
        file=f"exhibits/data/{sheet}.csv"
        rev=subprocess.check_output(["git","-C",str(repo),"log","-1","--format=%H","--",file],text=True).strip()
        with (repo/file).open() as f:
            for i,row in enumerate(csv.DictReader(f),1):
                for j,col in enumerate(columns):
                    if sheet=="T1-resources" and col=="Prompt KV GiB" and "×" not in row[col]:
                        continue
                    for k,m in enumerate(TOKEN.finditer(row[col])):
                        yield dict(id=f"T-{sheet}-{i}-{j}-{k}",meaning=f"{sheet} row {i} | {col} | term {k+1}",
                                   value=m[0],n=1,dataset="Configuration",protocol=row.get("Protocol","confirmation sampling"),
                                   unit="positions" if sheet=="A-split" or j==0 else "GiB",source_file=file,source_commit=rev,asset=sheet)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    rows=list(entries(a.repo))
    with a.out.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
