import json
from pathlib import Path


def read_manifest(path):
    rows = []
    with Path(path).open("r", encoding="utf-8") as fin:
        for line in fin:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_manifest(path, manifest):
    with Path(path).open("w", encoding="utf-8") as fout:
        for row in manifest:
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
