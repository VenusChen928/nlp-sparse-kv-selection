"""Materialize the prospectively registered fixed positions from read-only official pools."""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ("niah_multikey_2", "niah_multivalue", "niah_multikey_3")
KEY = re.compile(r" for (\S+) mentioned in the provided text\?")
SPLIT = "RULER_fixed150_confirmation"
NAME = "fixed150-128k"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def identity(row):
    key, = KEY.findall(row["input"].rsplit("\n", 1)[-1])
    target = json.dumps([key, sorted(row["outputs"])], separators=(",", ":"))
    return digest(row["input"]), digest(target)


def verified_rows(path, expected):
    checksum = hashlib.sha256()
    with path.open("rb") as f:
        for line in f:
            checksum.update(line)
            yield json.loads(line)
    if checksum.hexdigest() != expected:
        raise ValueError(f"source hash mismatch: {path}")


def select(legacy, data_out, manifest_out):
    if data_out.resolve() != ROOT/"artifacts/inputs"/NAME or manifest_out.resolve() != ROOT/"provenance/splits"/NAME:
        raise ValueError("Use the dedicated confirmation destinations")
    roots = json.loads((ROOT/"provenance/upstream.json").read_text())
    assert legacy.resolve() == Path(roots["local_roots_at_audit"]["LEGACY_ROOT"])
    pin = ROOT/"provenance/ruler50_manifest.json"
    mh = hashlib.sha256(pin.read_bytes()).hexdigest()
    assert mh == next(x["sha256"] for x in roots["files"] if x["use"]=="benchmark_subset_manifest")
    cells = json.loads(pin.read_bytes())["files"]
    texts, targets = set(), set()
    source_cells = {}
    for c in cells:
        if c["context_length"] == 131072:
            source_cells[c["dataset"]] = c
        for row in verified_rows(legacy/c["output_path"], c["output_sha256"]):
            texts.add(digest(row["input"]))
            if c["dataset"] in TASKS:
                targets.add(identity(row)[1])
    if data_out.exists() or manifest_out.exists():
        raise FileExistsError("Confirmation seal already exists")
    seal = dict(split=SPLIT, length=131072, rule_revision="12f1f6b",
                development_manifest_sha256=mh, panels={}, substitutions=[], missing=[])
    with tempfile.TemporaryDirectory(dir=data_out.parent) as tmp:
        stage = Path(tmp)/NAME
        stage.mkdir()
        for task in TASKS:
            c = source_cells[task]
            assert c["source_positions"] == list(range(5,500,10))
            pool = list(verified_rows(legacy/c["source_path"], c["source_sha256"]))
            assert len(pool) == c["source_rows"] == 500
            folder = stage/task
            folder.mkdir()
            path = folder/"131072.jsonl"
            rows = []
            with path.open("x") as out:
                for base in range(0,500,10):
                    for offset in (1,4,8):
                        rejected = []
                        for pos in (base+d for d in (offset,2,3,6,7,9,0)):
                            row = pool[pos]
                            text_hash, target_hash = identity(row)
                            if text_hash in texts or target_hash in targets:
                                rejected.append(dict(position=pos, input_duplicate=text_hash in texts,
                                                     target_duplicate=target_hash in targets))
                                continue
                            texts.add(text_hash)
                            targets.add(target_hash)
                            rows.append(dict(subset_position=len(rows), source_position=pos,
                                             source_index=row["index"], input_sha256=text_hash,
                                             target_instance_sha256=target_hash))
                            if rejected:
                                seal["substitutions"].append(dict(task=task, requested=base+offset,
                                                                  tried=rejected, selected=pos))
                            out.write(json.dumps({"task":task, **row}, ensure_ascii=False)+"\n")
                            break
                        else:
                            seal["missing"].append(dict(task=task, requested=base+offset, tried=rejected))
            seal["panels"][task] = dict(source_path=c["source_path"], source_sha256=c["source_sha256"],
                                        data_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), rows=rows)
        if seal["missing"]:
            raise ValueError(json.dumps(dict(missing=seal["missing"], substitutions=seal["substitutions"])))
        manifest = json.dumps(seal, indent=2)+"\n"
        (stage/"manifest.json").write_text(manifest)
        stage.rename(data_out)
    manifest_out.mkdir()
    (manifest_out/"manifest.json").write_text(manifest)
    (manifest_out/"SHA256SUMS").write_text(digest(manifest)+"  manifest.json\n")
    print("Fixed cohort:", {t:len(p["rows"]) for t,p in seal["panels"].items()},
          "substitutions", len(seal["substitutions"]), "missing", len(seal["missing"]), digest(manifest))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("legacy-root", "data-output", "manifest-output"):
        p.add_argument("--"+name, required=True, type=Path)
    args = p.parse_args()
    select(args.legacy_root, args.data_output, args.manifest_output)
