# Sparse KV selection · submission code

| Path inside the archive | Contents |
|---|---|
| `src/kv_selection/`, `src/native/` | Matched replay, evidence masks, original native policies, pinned RULER scorer |
| `experiments/`, `scripts/`, `tests/` | Arm definitions, CPU checks, Slurm entry points |
| `configs/resolved/`, `provenance/`, `manifests/`, `protocol/`, `runs/` | Registered configurations, input identities, native configuration pins, study decisions and run history |
| `analysis/` | CPU scoring, inference audits, figure/table generation and package verification |
| `results/` | Compact results including native prediction/reference exports and matched per-item official scores with identity hashes |
| `report/data/`, `report/numbers.csv`, `report/claims.csv` | Machine-readable figure and table inputs, numeric lineage and scoped writing claims |

From the unzipped root, run `python analysis/verify_submission.py` with Python 3.11, NumPy and PyYAML. This CPU check re-scores the 23,400 native predictions with the pinned official metric. It recomputes both corrected five-test families (paired differences, bootstrap intervals, raw p and Holm p) and the published exploratory pairs from compact item scores. It checks ledger bindings, claim IDs and the digests of packaged measurement sources. The package contains results through the corrected four-arm RQ3 comparison. The final prefix arm has a submission receipt and CPU mask certificates.

On the project HPC, set `PROJECT_DIR="$PWD/src/native"` and `REQUIRE_MODEL_PATH=0`, export both variables and run `"$PROJECT_DIR/infra/hpc/python.sh" "$PWD/analysis/verify_submission.py"`. Report rendering uses the original repository and archived inputs. Full inference traces, raw evaluator files and selection tensors are under the project's ignored `artifacts/`. The read-only model and benchmark locations are in `provenance/upstream.json`. The ZIP contains compact model outputs and references, with no model weights or benchmark input text. The adjacent TSV lists every archive member, byte size and SHA-256.
