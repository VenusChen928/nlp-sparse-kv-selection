"""Assemble corrected rosters and invoke the unmodified five-test analysis in an isolated directory."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from layout import translate

ROOT = Path(__file__).resolve().parents[1]
FREEZE = "8f0c947db8de3bbb79a918921c0128a88415ea1d"


def roster(path):
    with path.open() as f:
        return [(i, task, Path(cfg), json.loads(Path(cfg).read_bytes())) for i, task, cfg in csv.reader(f, delimiter="\t")]


def run(input_root, output):
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f, delimiter="\t")}
    batch = roster(input_root / "e5-correction-20261211/tasks.tsv")
    assert len(batch) == 10 and {int(i) for i, *_ in batch} == set(range(10))
    # Configuration and status only until the entire corrected cohort is scored.
    for i, task, path, cfg in batch:
        entry = registry[cfg["run_id"]]
        if entry["status"] != "official_scored":
            raise ValueError(f"Corrected outcomes remain sealed: {cfg['run_id']} is {entry['status']}")
        assert cfg["eviction_policy"] == "lowest_eligible_pooled_vote" and cfg["task"] == task
        assert Path(entry["output_path"]) == path.parent and cfg["array_index"] == int(i)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as workspace:
        stage = Path(workspace)
        for directory in ("analysis", "results/matched_development", "export"):
            (stage / directory).mkdir(parents=True)
        # The frozen scripts import their peers using the original directory tree.
        for folder in ("baselines", "kv_selection", "experiments/matched_replay",
                       "provenance/splits", "provenance", "provenance/runs"):
            link = stage / translate(folder, reverse=True)
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(ROOT / folder, target_is_directory=True)
        for name in ("primary_tests.py", "matched_development.py", "seal_confirmation.py"):
            rel = f"analysis/{name}"
            (stage / rel).write_bytes(subprocess.check_output(["git", "-C", str(ROOT), "show", f"{FREEZE}:{rel}"]))
        archive = Path("results/matched_development/provenance.json")
        catalog = json.loads((ROOT / archive).read_bytes())
        parents = {}
        for i, task, path, cfg in batch:
            if int(i) >= 8:
                continue
            entry = registry[cfg["run_id"]]
            parents[cfg["parent_run_id"]] = (i, task, path, cfg)
            if cfg["split"] == "RULER_50_development":
                digests = dict(s.split(maxsplit=1)[::-1] for s in (path.parent / "retained.sha256").read_text().splitlines())
                meta = {k:entry[k] for k in ("run_id","config_sha256","code_revision","split","manifest_sha256","job_id")}
                meta.update(task=task, protocol=cfg["protocol"], data_sha256=cfg["data_sha256"],
                            traces_sha256=digests["items.jsonl"], item_scores_sha256=digests["official/item_scores.csv"])
                catalog["runs"].append(meta)
        assert len(parents) == 8
        (stage / archive).write_text(json.dumps(catalog))
        joined = []
        for split, campaign in (("development", "matched-h100-20261209"), ("confirmation", "matched-h100-20261210")):
            replaced = []
            table = stage / f"{split}.tsv"
            with table.open("w") as f:
                for i, task, path, cfg in roster(input_root / campaign / "tasks.tsv"):
                    if cfg["run_id"] in parents:
                        i, task, path, new = parents[cfg["run_id"]]
                        assert new["input_identities"] == cfg["input_identities"] and new["arms"] == cfg["arms"]
                        replaced.append(new["run_id"])
                    print(i, task, path, sep="\t", file=f)
            assert len(set(replaced)) == (6 if split == "confirmation" else 2)
            destination = stage / "export" / split
            subprocess.run([sys.executable, str(stage / "analysis/primary_tests.py"), "--stage", split,
                            "--table", str(table), "--output", str(destination)], check=True)
            historic = ("matched_confirmation/primary.csv" if split == "confirmation" else "matched_development/primary-frozen.csv")
            with (ROOT / "results" / historic).open() as old, (destination / "primary.csv").open() as new:
                pairs = list(zip(csv.DictReader(old), csv.DictReader(new), strict=True))
            assert len(pairs) == 5
            for old, new in pairs:
                assert [old[k] for k in ("stage", "experiment", "task", "left", "right", "n")] == [
                    new[k] for k in ("stage", "experiment", "task", "left", "right", "n")]
                if old["experiment"] != "E5":
                    assert {k:v for k,v in old.items() if k != "p_holm"} == {k:v for k,v in new.items() if k != "p_holm"}
                joined.extend([dict(family_version=label, **row) for label, row in
                               (("historical_high_rank",old), ("registered_low_rank",new))])
        with (stage / "export/primary-versions.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=joined[0], lineterminator="\n")
            w.writeheader()
            w.writerows(joined)
        (stage / "export").rename(output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(a.runs.resolve(), a.output.resolve())
