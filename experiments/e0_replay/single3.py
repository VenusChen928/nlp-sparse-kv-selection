"""Join the registered Snap mask anchor to the 48 saved native errors."""
import csv
from pathlib import Path

from preflight import ROOT, sha


def join_native_errors(cfg, source, records, scores):
    path = ROOT/"results/failure_analysis/single3_snap_uuid_errors.csv"
    if sha(path) != cfg["native_errors_sha256"]:
        raise ValueError("native single-3 error table differs from preview")
    with path.open(newline="") as f:
        native = list(csv.DictReader(f))
    assert cfg["n"] == len(records) == len(scores) == 50
    assert len(native) == len({r["subset_position"] for r in native}) == 48
    for row in native:
        pos = int(row["subset_position"])
        r = records[pos,"snap_correct"]
        assert row["task"] == r["task"] == "niah_single_3" and int(row["length"]) == cfg["length"]
        assert int(row["source_index"]) == r["index"] and row["input_sha256"] == r["input_sha256"]
        assert source[pos]["outputs"] == [row["gold_uuid"]]
        v = r["steps"][0]["visibility"]
        row.update(replay_run_id=cfg["run_id"],full_span_head_fraction=v["full"],
                   mean_token_coverage=v["mean_token"],union_full=v["union_full"],
                   evidence_access=("some_head_full" if v["full"] else
                                    "fragment_only" if v["mean_token"] else "no_target_token"),
                   replay_item_score=scores[pos,"snap_correct"],replay_prediction=r["pred"])
    with (Path(cfg["output"])/"single3_native_errors_replay.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(native[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(native)
