"""Bind print panels to the archived paper registry and to their scored source cells."""
import csv
import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path
from statistics import median

NATIVE = ("FullKV", "Random KV Drop", "StreamingLLM postprefill", "SnapKV", "Quest p8", "Quest p16")
GROUPS = {
    "Retrieval": ("single-1", "single-2", "single-3", "multikey-1", "multikey-2",
                  "multikey-3", "multivalue", "multiquery"),
    "Multi-hop": ("VT",), "Aggregation": ("CWE", "FWE"), "QA": ("QA-1", "QA-2"),
}
CONTROLLED = ("single-3", "multikey-2", "multikey-3", "multivalue", "QA-1", "CWE")
LENGTHS = [4096 * 2**i for i in range(6)]
FIELDS = ("figure", "row", "series", "role", "value", "id")


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def task_name(raw):
    if raw.startswith("niah_"):
        return raw[5:].replace("_", "-")
    return raw.upper().replace("_", "-")


@lru_cache(None)
def revision(repo, path):
    return subprocess.check_output(["git", "-C", str(repo), "log", "-1", "--format=%H", "--", path],
                                   text=True).strip()


def prepare(repo):
    ledger = {r["id"]: r for r in read(repo / "exhibits/numbers.csv")}
    by_meaning = {(r["asset"], r["meaning"]): r for r in ledger.values()}
    archived = read(repo / "results/paper/figure-values.csv")
    archived += read(repo / "results/posthoc/report-v16/bindings/figure-values.csv")
    lookup = {(r["figure"], r["panel"], r["row"], r["series"], r["role"]): r for r in archived}
    points, new = [], []

    def bind(figure, row, series, entry, role="value", expected=None):
        if expected is not None and not math.isclose(float(entry["value"]), expected, rel_tol=0, abs_tol=2e-13):
            raise ValueError((figure, row, series, entry, expected))
        points.append(dict(figure=figure, row=row, series=series, role=role,
                           value=entry["value"], id=entry["id"]))

    def measure(figure, row, series, path, n, value, suffix, unit):
        ident = "V2-" + suffix
        entry = dict(id=ident, meaning=" | ".join((figure, row, series)), value=str(value), n=n,
                     dataset="RULER_50 development", protocol="matched replay", unit=unit,
                     source_file=path, source_commit=revision(repo, path), asset=figure)
        new.append(entry)
        bind(figure, row, series, entry)

    for r in read(repo / "results/ruler_baselines/scores_by_length.csv"):
        if r["method"] in NATIVE:
            length = str(int(r["context_length"]) // 1024) + "K"
            entry = lookup["native", "macro", length, r["method"], "value"]
            bind("native_length", length, r["method"], entry, expected=float(r["macro_mean_ruler_score"]))
    for r in read(repo / "results/ruler_baselines/scores_by_task_length.csv"):
        if r["context_length"] == "131072" and r["method"] in NATIVE:
            row = r["task"].removeprefix("niah_").replace("_", "-") if r["task"].startswith("niah_") else r["task"]
            entry = lookup["native", "tasks", row, r["method"], "value"]
            bind("native_heatmap", task_name(r["task"]), r["method"], entry,
                 expected=float(r["ruler_score"]))

    transfers = {("primary_effects", "effect"): "primary_effects", ("rq1_signal", "errors"): "rq1_errors",
                 ("rq2_timing", "score"): "rq2a_scores", ("rq2_timing", "visibility"): "rq2a_single3",
                 ("rq3_evidence", "error shares"): "rq3_errors"}
    for r in archived:
        fig = transfers.get((r["figure"], r["panel"]))
        if r["figure"] == "rq3_evidence" and r["panel"] == "score" and r["series"] != "Oracle":
            fig = "rq3_multikey3" if r["row"] == "multikey-3" else "rq3_qa1"
        if fig and r["role"] != "n":
            bind(fig, r["row"], r["series"], r, r["role"])

    prefix = "Snap + Gold + prefix"
    for task, fig in (("multikey-3", "rq3_multikey3"), ("qa_1", "rq3_qa1")):
        unit = "Whole needle" if task == "multikey-3" else "Document"
        bind(fig, task, prefix, by_meaning["T-RQ3", f"{task} / {unit} | {prefix}"])
        for role in ("low", "high"):
            key = f"rq3_evidence | score | {task} | {prefix} | {role}"
            bind(fig, task, prefix, by_meaning["rq3_evidence", key], role)

    path = "results/matched_development/mechanisms.json"
    signal = json.loads((repo / path).read_text())["e1"]
    for name, arm in (("True", "snap_correct"), ("Blind", "snap_blind"), ("Mismatched", "snap_mismatched")):
        target = by_meaning["A-development", f"multikey-2 / {arm} | Target full, first %"]
        bind("rq1_access", name, "Target", target, expected=100 * signal[arm]["target_full"])
        measure("rq1_access", name, "Donor", path, 50, 100 * signal[arm]["donor_full"],
                "donor-" + name.lower(), "percent of heads")

    path = "results/matched_development/arms.csv"
    for r in read(repo / path):
        if r["task"] != "niah_multikey_3" or r["arm"] not in ("quest8", "quest16"):
            continue
        page = "p" + r["arm"][5:]
        for clock, col in (("First", "first_"), ("Across", "step_mean_")):
            full = by_meaning["A-development", f"multikey-3 / {r['arm']} | Target full, {clock.lower()} %"]
            bind("rq2b_complete", clock, page, full, expected=100 * float(r[col + "full"]))
            measure("rq2b_coverage", clock, page, path, int(r["n"]), 100 * float(r[col + "mean_token"]),
                    f"coverage-{page}-{clock.lower()}", "percent of target tokens")
            for role in ("value", "low", "high"):
                entry = lookup["rq2_unit", clock, "multikey-3 / dev", page, role]
                expected = 100 * float(r[col + "distractor_fraction_of_visible_prompt"]) if role == "value" else None
                bind("rq2b_distractor", clock, page, entry, role, expected)

    path = "results/matched_development/multivalue-emission/events.csv"
    events = read(repo / path)
    for label, old, field, size in (("Both emitted", "both emitted", "frozen_at", 74),
                                   ("Frozen missed", "missed", "frozen_at_dynamic_step", 125)):
        cohort = [r for r in events if r["dynamic_at"] and r[field]
                  and (bool(r["frozen_at"]) == (field == "frozen_at"))]
        assert len(cohort) == size
        frozen = lookup["rq2_timing", "emission", "Frozen · " + old, "IQR", "value"]
        bind("rq2a_emission", label, "Frozen", frozen, expected=median(float(r[field]) for r in cohort))
        measure("rq2a_emission", label, "Per-step", path, size, median(float(r["dynamic_at"]) for r in cohort),
                "emission-" + ("both" if field == "frozen_at" else "missed"), "median percent of sparse heads")
    return points, new
