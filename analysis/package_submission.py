"""Package a committed source tree with hash-verified resolved run configurations."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PATHS = ("analysis","src","experiments","scripts","tests","results","report/data","report/claims.csv",
         "report/numbers.csv","protocol","provenance","manifests","runs","WORKSPACE_PLAN.md",
         "docs/KV_SELECTION_AUDIT.md","docs/REPRODUCTION.md","submission/README.md")


def package(revision, runs, output):
    cmd = ["git","-C",str(ROOT)]
    revision = subprocess.check_output([*cmd,"rev-parse","--verify",revision+"^{commit}"],text=True).strip()
    tar = subprocess.check_output([*cmd,"archive","--format=tar",revision,"--",*PATHS])
    entries = {}
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        for item in archive:
            if item.isdir():
                continue
            assert item.isfile(), item.name
            path = item.name if item.name!="submission/README.md" else "README.md"
            entries[path] = (archive.extractfile(item).read(),bool(item.mode & 0o111))
    registry = csv.DictReader(io.StringIO(entries["runs/registry.tsv"][0].decode()),delimiter="\t")
    for r in registry:
        rid = r["run_id"]
        assert Path(rid).name == rid and rid
        data = (runs/rid/"config.json").read_bytes()
        assert hashlib.sha256(data).hexdigest() == r["config_sha256"],rid
        cfg = json.loads(data)
        assert cfg["run_id"] == rid
        entries[f"configs/resolved/{rid}.json"] = (data,False)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        tmp = Path(scratch)/output.name
        manifest = Path(scratch)/(output.stem+"_manifest.tsv")
        with zipfile.ZipFile(tmp,"w") as archive, manifest.open("w",newline="") as inventory:
            w = csv.writer(inventory,delimiter="\t",lineterminator="\n")
            w.writerow(["path","bytes","sha256"])
            for name,(data,executable) in sorted(entries.items()):
                assert name.split("/")[0] not in ("artifacts",".git") and not Path(name).is_absolute()
                assert Path(name).suffix not in (".bin",".pt",".safetensors",".npy",".npz",".pyc")
                info = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                info.create_system = 3
                info.external_attr = (0o100755 if executable else 0o100644) << 16
                archive.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
                w.writerow([name,len(data),hashlib.sha256(data).hexdigest()])
        with zipfile.ZipFile(tmp) as archive:
            assert archive.testzip() is None and set(archive.namelist())==set(entries)
        tmp.replace(output)
        manifest.replace(output.parent/manifest.name)
    print(f"{revision}: {len(entries)} members; {output.stat().st_size:,} compressed bytes.")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--revision",required=True)
    p.add_argument("--runs",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    package(a.revision,a.runs.resolve(),a.output.resolve())
