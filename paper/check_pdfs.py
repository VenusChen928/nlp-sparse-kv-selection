"""Audit media boxes, embedded font types and TeX box diagnostics."""
import argparse
import re
import subprocess
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("--figures",required=True,type=Path)
p.add_argument("--log",action="append",default=[],type=Path)
a=p.parse_args()
expected_names={"design","native","primary_effects","rq1_signal","rq2_timing","rq2_unit","rq3_evidence"}
paths=sorted(a.figures.glob("*.pdf"))
assert {p.stem for p in paths}=={"fig_"+s for s in expected_names},"Missing or unexpected figure PDF"
for path in paths:
    info=subprocess.check_output(["pdfinfo",str(path)],text=True)
    width=float(re.search(r"Page size:\s*([\d.]+) x",info)[1])/72
    expected=2.65 if path.stem=="fig_rq2_unit" else 5.5
    assert abs(width-expected)<=.05,(path,width)
    lines=subprocess.check_output(["pdffonts",str(path)],text=True).splitlines()[2:]
    assert lines and all(re.search(r"(?:TrueType|Type 1C?)\s+\S+\s+yes\s+",s) for s in lines),(path,lines)
    assert all("LiberationSans" in s.replace("-","") or "LiberationSans" in s for s in lines),(path,lines)
    print(path.name, f"{width:.3f} in", "embedded fonts")
for path in a.log:
    bad=[s for s in path.read_text(errors="replace").splitlines() if "Overfull \\hbox" in s]
    assert not bad,(path,bad)
