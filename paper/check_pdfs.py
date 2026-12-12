"""Check the paper's figure geometry, embedded fonts, typesetting and rendered terminology."""
import argparse
import re
import subprocess
import unicodedata
from pathlib import Path


FIGURES = {"native", "primary_effects", "rq1_signal", "rq2_timing", "rq2_unit", "rq3_evidence"}
FORBIDDEN = re.compile(
    r"\b(?:E[0-5][ab]?\b\*?|X[1-5]\b|3a\b|MK\s*-\s*[23]\b|D\s*/\s*C\b|"
    r"Holm\s*-\s*5\b|Dev\.\s*expl\.?|Dev\.|Conf\.|post[\s-]+hoc\b|"
    r"arms?\b|anchors?\b|original\b|superseded\b|defective\b)", re.IGNORECASE)
DASHES = str.maketrans({c: "-" for c in "‐‑‒–—−"})
ORDER_TITLE = re.compile(r"^(?:[A-Z]\.\d+\s+)?Original vs\. corrected eviction order$", re.MULTILINE)
ORDER_ROW = re.compile(r"^original order \(highest ranks evicted\)(?=\s+\d)", re.MULTILINE)


def check_text(document):
    raw = subprocess.check_output(["pdftotext", "-raw", str(document), "-"], text=True)
    title_count = row_count = 0
    for page, content in enumerate(raw.split("\f"), 1):
        content = unicodedata.normalize("NFKC", content).translate(DASHES).replace("\xad", "")
        content = "\n".join(line.strip() for line in content.splitlines())
        # These are the literal revision-history heading and rows requested by the authors.
        content, titles = ORDER_TITLE.subn("", content)
        content, rows = ORDER_ROW.subn("", content)
        title_count += titles
        row_count += rows
        # Rejoin words broken by TeX across lines (e.g. "super-\nseded").
        joined = re.sub(r"(?<=[A-Za-z])-\n(?=[a-z])", "", content)
        match = FORBIDDEN.search(content) or FORBIDDEN.search(joined)
        if match:
            raise ValueError(f"{document}, page {page}: forbidden rendered text {match[0]!r}")
    if title_count > 1 or row_count > 2:
        raise ValueError(f"{document}: unexpected repetitions of the eviction-order heading or rows")
    print(f"{document.name}: rendered terminology passed")


def check_figures(directory):
    paths = sorted(directory.glob("*.pdf"))
    if {p.stem for p in paths} != {"fig_" + name for name in FIGURES}:
        raise ValueError(f"{directory}: missing or unexpected figure PDF")
    for path in paths:
        info = subprocess.check_output(["pdfinfo", str(path)], text=True)
        width = float(re.search(r"Page size:\s*([\d.]+) x", info)[1]) / 72
        expected = 2.65 if path.stem == "fig_rq2_unit" else 5.5
        if abs(width - expected) > .05:
            raise ValueError(f"{path}: width {width:.3f} in, expected {expected:.2f}")
        fonts = subprocess.check_output(["pdffonts", str(path)], text=True).splitlines()[2:]
        if not fonts or not all("LiberationSans" in row and
                                re.search(r"(?:TrueType|Type 1C?)\s+\S+\s+yes\s+", row) for row in fonts):
            raise ValueError(f"{path}: unexpected font inventory {fonts}")
        print(f"{path.name}: {width:.3f} in, embedded fonts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", required=True, type=Path)
    parser.add_argument("--document", required=True, type=Path)
    parser.add_argument("--log", action="append", default=[], type=Path)
    args = parser.parse_args()
    check_figures(args.figures)
    check_text(args.document)
    for path in args.log:
        lines = path.read_text(errors="replace").splitlines()
        failures = [s for s in lines if "Overfull \\hbox" in s or "undefined references" in s
                    or re.search(r"LaTeX Warning: Reference .* undefined", s)]
        if failures:
            raise ValueError(f"{path}: {failures}")
