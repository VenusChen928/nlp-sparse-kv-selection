"""Execute one registered development element using its pinned implementation."""
import json
import os
from pathlib import Path
import sys
from campaign import resolve, ROOT, register

c = json.loads(Path(sys.argv[1]).read_bytes())
job = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
try:
    assert c == resolve(c["posthoc_stage"], c["array_index"], c["code_revision"], Path(c["data_root"]))
    register(c, "running", job)
    if c["posthoc_stage"] == "x1":
        from run import run
        run(c)
        def initial(path):
            with path.open() as f:
                return {r["pos"]:(r["input_sha256"],r["prompt_sha256"],r["tokens"][0],
                                  r["steps"][0]["selection_sha256"]) for r in map(json.loads,f)}
        assert initial(Path(c["output"])/"items.jsonl") == initial(ROOT/"artifacts"/c["parent_run_id"]/"items.jsonl")
    else:
        from extended import run
        run(c)
except BaseException as exc:
    (Path(c["output"])/"failure.json").write_text(json.dumps({"reason":str(exc)})+"\n")
    register(c,"failed",job)
    raise
register(c,"official_scored",job)
