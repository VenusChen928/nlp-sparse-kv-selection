#!/usr/bin/env python3
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from RULER.pred_pipeline.io import make_record_uid

DEFAULT_CONTEXT_LENGTHS = "4096,8192,16384,32768,65536,131072"
RESULT_LAYOUTS = ("run_first", "task_first")
RULER_DATASETS = (
    "niah_single_1",
    "niah_single_2",
    "niah_single_3",
    "niah_multikey_1",
    "niah_multikey_2",
    "niah_multikey_3",
    "niah_multivalue",
    "niah_multiquery",
    "vt",
    "cwe",
    "fwe",
    "qa_1",
    "qa_2",
)


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def default_eval_output_dir(results_root: Path, run_id: str) -> Path:
    if results_root.name == "pred":
        return results_root.parent / "eval" / run_id
    return results_root / "eval" / run_id


def method_result_path(
    results_root: Path,
    result_layout: str,
    run_id: str,
    task: str,
    context_length: int,
    prediction_file_name: str,
) -> Path:
    if result_layout == "run_first":
        return results_root / run_id / task / str(context_length) / prediction_file_name
    if result_layout == "task_first":
        return results_root / task / run_id / str(context_length) / prediction_file_name
    raise ValueError(f"unsupported result layout: {result_layout!r}")


def read_jsonl(path: Path) -> List[Dict[str, object]]:
    rows = []
    with path.open("r", encoding="utf-8") as fin:
        for line in fin:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: Iterable[Dict[str, object]]) -> int:
    count = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fout:
        for row in rows:
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def build_eval_row(
    *,
    task: str,
    context_length: int,
    source_row: Dict[str, object],
    result_row: Dict[str, object],
    row_position: int,
    prediction_file_name: str,
) -> Dict[str, object]:
    source_index = source_row.get("index", row_position)
    result_index = result_row.get("index")
    if source_index != result_index:
        raise ValueError(
            f"{task}/{context_length} row {row_position}: "
            f"source index {source_index!r} != result index {result_index!r}"
        )

    result_position = result_row.get("source_row_position")
    if result_position != row_position:
        raise ValueError(
            f"{task}/{context_length} row {row_position}: "
            f"source_row_position is {result_position!r}, expected {row_position}"
        )
    expected_uid = make_record_uid(task, context_length, row_position, source_index)
    if result_row.get("record_uid") != expected_uid:
        raise ValueError(
            f"{task}/{context_length} row {row_position}: "
            f"record_uid is {result_row.get('record_uid')!r}, expected {expected_uid!r}"
        )

    source_outputs = source_row.get("outputs", [])
    result_answers = result_row.get("answers", [])
    if list(source_outputs) != list(result_answers):
        raise ValueError(
            f"{task}/{context_length} row {row_position}: "
            "source outputs do not match stored result answers"
        )

    if result_row.get("status") != "ok":
        raise ValueError(
            f"{task}/{context_length} row {row_position}: "
            f"status is {result_row.get('status')!r}, expected 'ok'"
        )

    pred = result_row.get("pred")
    if pred is None:
        raise ValueError(f"{task}/{context_length} row {row_position}: missing pred")
    if not str(pred).strip():
        raise ValueError(f"{task}/{context_length} row {row_position}: empty pred")

    return {
        "index": source_index,
        "input": source_row["input"],
        "outputs": source_outputs,
        "pred": str(pred),
        "others": {
            "id": result_row.get("case_name", f"{task}_{context_length}_{source_index}"),
            "task": task,
            "context_length": context_length,
            "source_index": source_index,
            "source_row_position": row_position,
            "method_result_case_name": result_row.get("case_name"),
            "method_result_path": str(
                Path(task) / str(context_length) / prediction_file_name
            ),
        },
    }


def align_result_rows(
    *,
    task: str,
    context_length: int,
    source_rows: List[Dict[str, object]],
    result_rows: List[Dict[str, object]],
) -> List[Dict[str, object]]:
    """Return result rows in source order, tolerating repair-appended JSONL order."""
    result_positions = [row.get("source_row_position") for row in result_rows]
    if all(isinstance(position, int) for position in result_positions):
        if len(set(result_positions)) != len(result_positions):
            raise ValueError(f"{task}/{context_length}: duplicate result source_row_position")
        expected_positions = set(range(len(source_rows)))
        if set(result_positions) != expected_positions:
            missing = sorted(expected_positions - set(result_positions))
            extra = sorted(set(result_positions) - expected_positions)
            raise ValueError(
                f"{task}/{context_length}: result source positions differ; "
                f"missing={missing[:10]} extra={extra[:10]}"
            )
        by_position = {int(row["source_row_position"]): row for row in result_rows}
        return [by_position[position] for position in range(len(source_rows))]

    source_indices = [row.get("index", pos) for pos, row in enumerate(source_rows)]
    result_indices = [row.get("index") for row in result_rows]
    if source_indices == result_indices:
        return result_rows

    if len(set(source_indices)) != len(source_indices):
        raise ValueError(
            f"{task}/{context_length}: source/result row order differs, but source "
            "indices are not unique; cannot safely realign repaired result rows"
        )
    if len(set(result_indices)) != len(result_indices):
        raise ValueError(
            f"{task}/{context_length}: source/result row order differs, but result "
            "indices are not unique; cannot safely realign repaired result rows"
        )
    if set(source_indices) != set(result_indices):
        missing = sorted(set(source_indices) - set(result_indices))
        extra = sorted(set(result_indices) - set(source_indices))
        raise ValueError(
            f"{task}/{context_length}: source/result index sets differ; "
            f"missing={missing[:10]} extra={extra[:10]}"
        )

    by_index = {row.get("index"): row for row in result_rows}
    return [by_index[index] for index in source_indices]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export stored RULER predictions to the JSONL layout expected by "
            "NVIDIA/RULER scripts/eval/evaluate.py."
        )
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--results-root", default="fullkv/ruler_results/pred")
    parser.add_argument(
        "--result-layout",
        choices=RESULT_LAYOUTS,
        default="run_first",
        help=(
            "run_first expects <root>/<run>/<task>/<length>; task_first expects "
            "<root>/<task>/<run>/<length>."
        ),
    )
    parser.add_argument("--data-root", default="RULER/data/RULER_50")
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory for task-level JSONL files. Defaults to "
            "<ruler-results-root>/eval/<run-id>."
        ),
    )
    parser.add_argument("--tasks", default=",".join(RULER_DATASETS))
    parser.add_argument("--context-lengths", default=DEFAULT_CONTEXT_LENGTHS)
    parser.add_argument("--expected-samples-per-length", type=int, default=50)
    parser.add_argument(
        "--prediction-file-name",
        default="FullKV.jsonl",
        help=(
            "Prediction file name under "
            "<results-root>/<run-id>/<task>/<context_length>/."
        ),
    )
    args = parser.parse_args()

    tasks = parse_csv(args.tasks)
    context_lengths = [int(item) for item in parse_csv(args.context_lengths)]
    results_root = Path(args.results_root)
    data_root = Path(args.data_root)
    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else default_eval_output_dir(results_root, args.run_id)
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "run_id": args.run_id,
        "source_results_root": str(results_root),
        "source_result_layout": args.result_layout,
        "source_data_root": str(data_root),
        "output_dir": str(output_dir),
        "official_eval_script": (
            "RULER/data/official/tools/nvidia_ruler_main_38da79d/scripts/eval/evaluate.py"
        ),
        "note": (
            "Per-record score and run summary score_string_match_* "
            "fields are internal sanity-check scoring. This export uses only "
            "stored model predictions (`pred`) plus official RULER_50 inputs and "
            "outputs so NVIDIA/RULER evaluate.py can compute final eval scores "
            "as a separate step."
        ),
        "prediction_file_name": args.prediction_file_name,
        "tasks": [],
    }

    total_rows = 0
    problems = []
    for task in tasks:
        eval_rows: List[Dict[str, object]] = []
        task_manifest = {
            "task": task,
            "output_file": str(output_dir / f"{task}.jsonl"),
            "contexts": [],
            "rows": 0,
        }
        for context_length in context_lengths:
            source_path = data_root / task / f"{context_length}.jsonl"
            result_path = method_result_path(
                results_root,
                args.result_layout,
                args.run_id,
                task,
                context_length,
                args.prediction_file_name,
            )
            if not source_path.exists():
                problems.append(f"missing source data: {source_path}")
                continue
            if not result_path.exists():
                problems.append(f"missing method result: {result_path}")
                continue

            source_rows = read_jsonl(source_path)
            result_rows = read_jsonl(result_path)
            expected = args.expected_samples_per_length
            if len(source_rows) != expected:
                problems.append(
                    f"{task}/{context_length}: source rows {len(source_rows)} != {expected}"
                )
            if len(result_rows) != expected:
                problems.append(
                    f"{task}/{context_length}: result rows {len(result_rows)} != {expected}"
                )
            if len(source_rows) != len(result_rows):
                problems.append(
                    f"{task}/{context_length}: source/result row mismatch "
                    f"{len(source_rows)} != {len(result_rows)}"
                )
                continue

            try:
                aligned_result_rows = align_result_rows(
                    task=task,
                    context_length=context_length,
                    source_rows=source_rows,
                    result_rows=result_rows,
                )
            except ValueError as exc:
                problems.append(str(exc))
                continue

            for row_position, (source_row, result_row) in enumerate(
                zip(source_rows, aligned_result_rows)
            ):
                eval_rows.append(
                    build_eval_row(
                        task=task,
                        context_length=context_length,
                        source_row=source_row,
                        result_row=result_row,
                        row_position=row_position,
                        prediction_file_name=args.prediction_file_name,
                    )
                )
            task_manifest["contexts"].append(
                {
                    "context_length": context_length,
                    "source_path": str(source_path),
                    "result_path": str(result_path),
                    "rows": len(result_rows),
                }
            )

        written = write_jsonl(output_dir / f"{task}.jsonl", eval_rows)
        task_manifest["rows"] = written
        manifest["tasks"].append(task_manifest)
        total_rows += written

    manifest["total_rows"] = total_rows
    manifest["problems"] = problems
    (output_dir / "export_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (output_dir / "README.md").write_text(
        "\n".join(
            [
                "# NVIDIA RULER Official Eval Input",
                "",
                f"Run ID: `{args.run_id}`",
                "",
                "This directory contains task-level prediction JSONL files exported",
                "from stored method inference results for NVIDIA/RULER",
                "`scripts/eval/evaluate.py`.",
                "",
                "The `score` field inside original prediction records and",
                "the `score_string_match_*` fields in run summaries are internal",
                "sanity-check scores computed during inference. The official eval",
                "outputs in this directory are computed separately from `pred` and",
                "the RULER `outputs` references.",
                "",
                "Re-run the export and NVIDIA/RULER evaluation through the",
                "repository's pinned container entrypoint:",
                "",
                "```bash",
                "RULER/evaluation/run_eval_in_singularity.sh \\",
                f"  --results-root {results_root} \\",
                f"  --result-layout {args.result_layout} \\",
                f"  --run-id {args.run_id} \\",
                f"  --data-root {data_root} \\",
                f"  --output-dir {output_dir} \\",
                f"  --prediction-file-name {args.prediction_file_name} \\",
                f"  --context-lengths {args.context_lengths} \\",
                f"  --tasks {args.tasks} \\",
                f"  --expected-samples-per-length {args.expected_samples_per_length}",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )

    if problems:
        for problem in problems:
            print(f"ERROR {problem}")
        raise SystemExit(1)

    print(f"exported_rows={total_rows}")
    print(f"output_dir={output_dir}")


if __name__ == "__main__":
    main()
