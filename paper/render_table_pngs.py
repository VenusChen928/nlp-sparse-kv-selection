"""Render self-contained table previews using the accepted PDF's numbering and cross-references."""
import argparse
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageChops


def render(upload, work, output):
    preamble = (upload / "main.tex").read_text().split(r"\begin{document}")[0]
    labels = [line for line in (upload / "main.aux").read_text().splitlines()
              if line.startswith(r"\newlabel{")]
    numbers = dict(re.match(r"\\newlabel\{([^}]+)\}\{\{([^}]*)", line).groups() for line in labels)
    for source in sorted((upload / "tables").glob("tab_*.tex")):
        folder = work / source.stem
        folder.mkdir(parents=True, exist_ok=True)
        key = re.search(r"\\label\{([^}]+)\}", source.read_text())[1]
        job = folder / "table.tex"
        job.write_text("\n".join([
            preamble, r"\begin{document}", r"\pagestyle{empty}",
            # Only figure/table numbers are referenced by the tables.
            *[rf"\expandafter\def\csname r@{name}\endcsname{{{{{number}}}{{}}}}"
              for name, number in numbers.items() if name != key],
            rf"\setcounter{{table}}{{{int(numbers[key])-1}}}",
            rf"\input{{tables/{source.name}}}", r"\end{document}"]))
        for _ in range(2):
            subprocess.run(["pdflatex", "-halt-on-error", "-interaction=batchmode",
                            f"-output-directory={folder}", str(job)], cwd=upload,
                           check=True, stdout=subprocess.DEVNULL)
        log = (folder / "table.log").read_text()
        if "Overfull \\hbox" in log or "undefined references" in log:
            raise ValueError(f"Check table preview log in {folder}")
        subprocess.run(["pdftoppm", "-r", "175", "-png", str(folder / "table.pdf"),
                        str(folder / "page")], check=True)
        pages = []
        for path in sorted(folder.glob("page-*.png")):
            with Image.open(path) as image:
                im = image.convert("RGB")
            bounds = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
            if bounds:
                pages.append(im.crop(bounds))
        canvas = Image.new("RGB", (max(p.width for p in pages)+40,
                                   sum(p.height for p in pages)+24*(len(pages)+1)), "white")
        y = 24
        for page in pages:
            canvas.paste(page, ((canvas.width-page.width)//2, y))
            y += page.height+24
        canvas.save(output / (source.stem+".png"), optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("upload", "work", "output"):
        parser.add_argument("--"+arg, type=Path, required=True)
    a = parser.parse_args()
    render(a.upload.resolve(), a.work.resolve(), a.output.resolve())
