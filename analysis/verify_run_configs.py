"""Verify the published run configurations and optionally restore hashes in memory."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re

from layout import GUIDE, translate


ROOT = Path(__file__).resolve().parents[1]
CONFIGS = "provenance/run_configs"
REGISTRY = "provenance/runs/registry.tsv"
MARKER = b"<slurm-account>"
ALIGNMENT = "experiments/ALIGNMENT.md"
ALIGNMENT_ORIGINAL = "5bb175b4d2e74ff248bd458e7954c8c2644d5fc6be4d5d7bb9461c1720f7d655"
ALIGNMENT_PUBLIC = "0322b4aead27e014cdcb6600d5b80116c3b41a31b85c26937c6a99e319e435e9"
ROW = re.compile(r"\| `([\w-]+)` \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \|")


def verify_bytes(name, data, original, public, account):
    if data.count(MARKER) != 1 or hashlib.sha256(data).hexdigest() != public:
        raise ValueError(f"Invalid redacted file: {name}")
    if account is not None and hashlib.sha256(data.replace(MARKER, account)).hexdigest() != original:
        raise ValueError(f"Original digest mismatch: {name}")


def verify_files(read, config_paths, account=None):
    """Use the same checks on the committed archive and on a local checkout."""
    rows = csv.DictReader(io.StringIO(read(REGISTRY).decode()), delimiter="\t")
    registry = {}
    for row in rows:
        rid = row["run_id"]
        if rid in registry:
            raise ValueError(f"Duplicate registry ID: {rid}")
        registry[rid] = row["config_sha256"]

    table = {}
    for line in read(f"{CONFIGS}/REDACTION.md").decode().splitlines():
        if line.startswith("| `"):
            match = ROW.fullmatch(line)
            if not match:
                raise ValueError("Malformed row in the redaction table")
            rid, original, public = match.groups()
            if rid in table or registry.get(rid) != original:
                raise ValueError(f"Invalid redaction record: {rid}")
            table[rid] = original, public
    expected = {f"{CONFIGS}/{rid}.json" for rid in registry}
    if not registry or registry.keys() != table.keys() or expected != set(config_paths):
        raise ValueError("Registry, redaction table and configuration IDs must match exactly")
    for rid, (original, public) in table.items():
        data = read(f"{CONFIGS}/{rid}.json")
        verify_bytes(rid, data, original, public, account)
        cfg = json.loads(data)
        if cfg["run_id"] != rid or cfg["account"] != MARKER.decode():
            raise ValueError(f"Invalid run ID or account field: {rid}")
    # Reverse only moved relative link paths before comparing with the published pin.
    guide = read(GUIDE)
    def original_link(match):
        target = translate(match[1].decode(), reverse=True, guide=guide)
        return target.encode()

    alignment = re.sub(rb"(?<=\]\(\.\./)([^)#]+)", original_link, read(ALIGNMENT))
    verify_bytes(ALIGNMENT, alignment, ALIGNMENT_ORIGINAL, ALIGNMENT_PUBLIC, account)
    return len(registry)


def verify(root=ROOT, account=None):
    paths = (p.relative_to(root).as_posix() for p in (root / CONFIGS).rglob("*.json"))
    return verify_files(lambda name: (root / name).read_bytes(), paths, account)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Check original hashes using SLURM_ACCOUNT")
    args = parser.parse_args()
    account = os.environ.get("SLURM_ACCOUNT")
    if args.restore and not account:
        parser.error("set SLURM_ACCOUNT for --restore")
    count = verify(account=account.encode() if args.restore else None)
    mode = "public and restored" if args.restore else "public"
    print(f"Verified {mode} hashes for {count} run configurations and the alignment document.")
