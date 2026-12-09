"""Seal source identities for the five primary comparisons without running any model."""
import argparse
import hashlib
import json
import re
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = {"niah_multikey_2": ["E1_correct_blind", "E1_correct_mismatched"],
         "niah_multivalue": ["E2_dynamic_frozen"],
         "niah_multikey_3": ["E3_p8_p16", "E5_gold_random"]}
KEY = re.compile(r" for (\S+) mentioned in the provided text\?")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def identity(row):
    question = row["input"].rsplit("\n", 1)[-1]
    key, = KEY.findall(question)
    instance = json.dumps([key, sorted(row["outputs"])], separators=(",", ":"))
    return row["index"], digest(row["input"]), digest(instance)


def verified_rows(path, expected):
    checksum = hashlib.sha256()
    with path.open("rb") as f:
        for line in f:
            checksum.update(line)
            yield json.loads(line)
    if checksum.hexdigest() != expected:
        raise ValueError(f"source hash mismatch: {path}")


def build(legacy, manifest_path):
    data = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(data).hexdigest()
    upstream = json.loads((ROOT/"provenance/upstream.json").read_text())
    expected_hash, = [r["sha256"] for r in upstream["files"] if r["use"] == "benchmark_subset_manifest"]
    assert manifest_sha == expected_hash and legacy.resolve() == Path(upstream["local_roots_at_audit"]["LEGACY_ROOT"])
    cells = json.loads(data)["files"]
    seen_inputs, seen_targets = set(), set()
    seen_ids = {task:set() for task in TESTS}
    dev_by_position = {}
    for cell in cells:
        task = cell["dataset"]
        rows = verified_rows(legacy/cell["output_path"], cell["output_sha256"])
        count = 0
        for pos, row in enumerate(rows):
            assert row["task"] == task and row["index"] == cell["source_indices"][pos]
            seen_inputs.add(digest(row["input"]))
            if task in TESTS:
                idx, text_hash, target_hash = identity(row)
                seen_targets.add(target_hash)
                seen_ids[task].add(idx)
                if cell["context_length"] == 131072:
                    dev_by_position[task, cell["source_positions"][pos]] = (idx, text_hash, target_hash)
            count += 1
        assert count == cell["sampled_rows"] == 50
    panels = {}
    for task, tests in TESTS.items():
        cell, = [c for c in cells if c["dataset"] == task and c["context_length"] == 131072]
        candidates = []
        pool_ids = Counter()
        for pos, row in enumerate(verified_rows(legacy/cell["source_path"], cell["source_sha256"])):
            idx, text_hash, target_hash = identity(row)
            pool_ids[idx] += 1
            if (task, pos) in dev_by_position:
                assert dev_by_position[task, pos] == (idx, text_hash, target_hash)
                continue
            if idx in seen_ids[task] or text_hash in seen_inputs or target_hash in seen_targets:
                continue
            rank = digest(f"42/{task}/131072/{pos}")
            candidates.append((rank, pos, idx, text_hash, target_hash))
        assert sum(pool_ids.values()) == cell["source_rows"] == 500
        chosen = []
        chosen_ids = set()
        for _, pos, idx, text_hash, target_hash in sorted(candidates):
            if idx in chosen_ids or text_hash in seen_inputs or target_hash in seen_targets:
                continue
            chosen.append(dict(source_position=pos, source_index=idx, input_sha256=text_hash,
                               target_instance_sha256=target_hash))
            chosen_ids.add(idx)
            seen_inputs.add(text_hash)
            seen_targets.add(target_hash)
            if len(chosen) == 150:
                break
        if len(chosen) != 150:
            raise ValueError(f"{task}: {len(candidates)} eligible candidates, {len(chosen)} distinct identities")
        assert not ({r["source_position"] for r in chosen} & set(cell["source_positions"]))
        ordered = sorted(chosen, key=lambda r:r["source_position"])
        panels[task] = dict(primary_tests=tests, source_path=cell["source_path"],
                            ambiguous_pool_rows=sum(n for n in pool_ids.values() if n > 1),
                            source_sha256=cell["source_sha256"], eligible_before_dedup=len(candidates),
                            rows=[dict(subset_position=i, **r) for i,r in enumerate(ordered)])
    return dict(split="RULER_fresh150_confirmation", length=131072, seed=42,
                rank="SHA256 of UTF-8 42/<task>/131072/<source_position>, ascending",
                identity_check="Exact input across every RULER_50 file, source index within task across lengths, "
                               "key plus sorted reference values across the three synthetic tasks, and 128K pool position within task",
                ruler50_manifest_sha256=manifest_sha, development_cells_screened=len(cells),
                panels=panels)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--legacy-root", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    args = p.parse_args()
    panel = build(args.legacy_root, ROOT/"provenance/ruler50_manifest.json")
    out = args.output_dir.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(panel, indent=2) + "\n").encode()
    checksum = hashlib.sha256(encoded).hexdigest()
    if out.exists():
        assert (out/"manifest.json").read_bytes() == encoded
        assert (out/"SHA256SUMS").read_text() == f"{checksum}  manifest.json\n"
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp)/out.name
            stage.mkdir()
            (stage/"manifest.json").write_bytes(encoded)
            (stage/"SHA256SUMS").write_text(f"{checksum}  manifest.json\n")
            for path in stage.iterdir():
                path.chmod(0o444)
            stage.rename(out)
    print(f"Sealed {sum(len(p['rows']) for p in panel['panels'].values())} identities. SHA-256 {checksum}")
