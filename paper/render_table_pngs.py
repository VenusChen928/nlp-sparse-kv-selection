"""Render figure pages or caption-free tabular fragments at their manuscript dimensions."""
import argparse
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageOps


def raster(pdf, work):
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-r", "190", "-png", str(pdf), str(work/"page")], check=True)
    images = []
    for path in sorted(work.glob("page-*.png")):
        with Image.open(path) as page:
            page = page.convert("RGB")
        box = ImageChops.difference(page, Image.new("RGB", page.size, "white")).getbbox()
        if box:
            images.append(ImageOps.expand(page.crop(box), border=16, fill="white"))
    return images


def tables(upload, work, out):
    preamble = (upload/"main.tex").read_text().split(r"\begin{document}")[0]
    labels = re.findall(r"\\newlabel\{([^}]+)\}\{\{([^}]*)", (upload/"main.aux").read_text())
    refs = [rf"\expandafter\def\csname r@{key}\endcsname{{{{{number}}}{{}}}}" for key, number in labels]
    for source in sorted((upload/"tables").glob("tab_*.tex")):
        if "_cont" in source.stem:
            continue
        folder = work/source.stem
        folder.mkdir(parents=True, exist_ok=True)
        parts = [source, *sorted(source.parent.glob(source.stem+"_cont*.tex"))]
        body = [rf"\noindent\begin{{minipage}}{{\linewidth}}\centering\tablebody{{{p.stem}}}\end{{minipage}}\clearpage"
                for p in parts]
        job = folder/"table.tex"
        job.write_text("\n".join([preamble, r"\begin{document}\pagestyle{empty}", *refs, *body, r"\end{document}"]))
        subprocess.run(["pdflatex", "-halt-on-error", "-interaction=batchmode", f"-output-directory={folder}",
                        str(job)], cwd=upload, stdout=subprocess.DEVNULL, check=True)
        pages = raster(folder/"table.pdf", folder)
        assert len(pages) == len(parts)
        img = Image.new("RGB", (max(p.width for p in pages), sum(p.height for p in pages)), "white")
        y = 0
        for part in pages:
            img.paste(part, ((img.width-part.width)//2, y))
            y += part.height
        img.save(out/(source.stem+".png"), optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--upload", type=Path)
    group.add_argument("--figure-preview", type=Path)
    for field in ("work", "output"):
        parser.add_argument("--"+field, type=Path, required=True)
    a = parser.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    if a.upload:
        tables(a.upload.resolve(), a.work.resolve(), a.output)
    else:
        names = ["native", "rq1", "rq2a", "rq2b", "rq3", "primary_effects", "rq3_errors", "rq2a_single3"]
        for name, page in zip(names, raster(a.figure_preview, a.work), strict=True):
            page.save(a.output / f"fig_{name}.png", optimize=True)
