"""Build an uploadable, self-contained archive from the final paper sources and exhibits."""
import argparse
from pathlib import Path
import zipfile


def package(paper,build,out):
    src=paper/"overleaf"
    files={k:src/k for k in ("main.tex","macros.tex","references.bib","neurips_2026.sty","README.md")}
    files["figure_blocks.tex"] = paper/"figure_blocks.tex"
    for folder,pattern in (("figures","fig_*.pdf"),("tables","tab_*.tex")):
        paths=sorted((build/folder).glob(pattern))
        if not paths:
            raise ValueError(f"No {folder} in {build}")
        files.update({folder+"/"+p.name:p for p in paths})
    tmp=out.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp,"w") as z:
        for name,path in sorted(files.items()):
            info=zipfile.ZipInfo(name,(2026,12,12,0,0,0))
            z.writestr(info,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    tmp.replace(out)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("paper","build","out"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    package(a.paper,a.build,a.out)
