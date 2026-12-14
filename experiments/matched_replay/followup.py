"""Resolve the 27 confirmation chunks and two exploratory development arms from scored anchors."""
import argparse
import csv
from functools import lru_cache
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from matrix import CONFIRMATION, QA_RESTORATION
from preflight import ROOT, git, model_files, register, sha

PRIMARY_ARMS = [
    ("niah_multikey_2","snap_correct"),("niah_multikey_2","snap_blind"),("niah_multikey_2","snap_mismatched"),
    ("niah_multivalue","quest8"),("niah_multivalue","quest_frozen"),
    ("niah_multikey_3","quest8"),("niah_multikey_3","quest16"),("niah_multikey_3","snap_gold"),
    ("niah_multikey_3","snap_random")]
MAP = [(t,a,s) for t,a in PRIMARY_ARMS for s in range(3)] + [("qa_1","snap_gold",0),("qa_1","snap_random",0)]
INPUT = ROOT/"artifacts/inputs/fixed150-128k"
MANIFEST = ROOT/"provenance/splits/fixed150-128k/manifest.json"
BATCH = ROOT/"artifacts/matched-h100-20261210"
QA_BUDGET = ROOT/"results/gold_evidence/qa1-document-fit.csv"


@lru_cache
def development(task,arm):
    label = arm if task!="qa_1" else "snap_correct"
    run = f"dev-matched-20261209a-{task}-{label}"
    path = ROOT/"artifacts"/run/"config.json"
    prov, = [r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_text())["runs"] if r["run_id"]==run]
    assert sha(path)==prov["config_sha256"] and prov["split"]=="RULER_50_development"
    return json.loads(path.read_text())


def resolved(i,revision):
    task,arm,part=MAP[i]
    qa=task=="qa_1"
    template=development(task,arm)
    cfg=dict(template)
    positions=list(range(50*part,50*(part+1)))
    rid=f"{'dev-e5qa' if qa else 'confirm'}-20261210a-{task}-{arm}-s{part}"
    out=ROOT/"artifacts"/rid
    files=[*template["code_files"],"experiments/matched_replay/followup.py"]
    cfg.update(experiment=QA_RESTORATION if qa else CONFIRMATION, run_id=rid, arms=[arm], output=str(out),
               evaluation_root=str(out/"official"), code_revision=revision, code_files={f:sha(ROOT/f) for f in files},
               array_index=i, item_positions=positions, label_positions=positions, dependency_rule=None,
               parent_run_id=template["run_id"], parent_config_sha256=sha(Path(template["output"])/"config.json"),
               plan_sha256=sha(ROOT/"archive/WORKSPACE_PLAN.md"))
    if qa:
        cfg.update(restoration_policy="eligible_document_prefix", document_fit_sha256=sha(QA_BUDGET))
        with QA_BUDGET.open() as f:
            fit=list(csv.DictReader(f))
        assert len(fit)==50 and sum(r["restoration"]=="partial" for r in fit)<=10
        assert all(cfg["input_identities"][r["subset_position"]][1]==r["input_sha256"] for r in fit)
    else:
        manifest=json.loads(MANIFEST.read_bytes())
        assert sha(MANIFEST)==sha(INPUT/"manifest.json")== (MANIFEST.parent/"SHA256SUMS").read_text().split()[0]
        assert manifest["split"]=="RULER_fixed150_confirmation" and not manifest["missing"]
        panel=manifest["panels"][task]
        idx=panel["rows"]
        assert len(idx)==150 and all(r["subset_position"]==p for p,r in enumerate(idx))
        cfg.update(data_root=str(INPUT),data_sha256=panel["data_sha256"], split=manifest["split"],
                   manifest_sha256=sha(MANIFEST), input_identities={str(p):[idx[p]["source_index"],idx[p]["input_sha256"]] for p in positions})
    return cfg


def verify_followup(cfg):
    assert 0 <= cfg["array_index"] < len(MAP) and resolved(cfg["array_index"],cfg["code_revision"])==cfg
    assert cfg["time_limit"]=="02:00:00" and cfg["array_concurrency"]==10 and cfg["dependency_rule"] is None
    assert cfg["prompt_limit"]==1920 and cfg["snap_voted"]==1888 and cfg["snap_protected"]==32
    assert cfg["model_files"]==model_files()
    for name,checksum in cfg["model_files"].items():
        assert sha(Path(cfg["model_root"])/name)==checksum
    assert cfg["data_sha256"]==sha(Path(cfg["data_root"])/cfg["task"]/"131072.jsonl")
    assert sha(ROOT/"experiments/ALIGNMENT.md")==cfg["alignment_sha256"]
    pins={r["use"]:r["sha256"] for r in json.loads((ROOT/"provenance/upstream.json").read_bytes())["files"]}
    assert sha(cfg["evaluator"])==pins["official_evaluator"] and sha(cfg["metric"])==pins["official_metric"]
    assert sha(Path(cfg["qa_root"])/"squad_gold.json")==pins["qa1_document_labels"]


def prepare(data,output):
    if data.resolve()!=INPUT or output.resolve()!=BATCH:
        raise ValueError("Use the registered input and campaign roots")
    if git("status","--porcelain","--","baselines","kv_selection","experiments","docs/design","provenance/splits","analysis","archive/WORKSPACE_PLAN.md",str(QA_BUDGET)):
        raise ValueError("Commit the reviewed implementation and inputs before dispatch")
    revision=git("rev-parse","HEAD")
    configs=[resolved(i,revision) for i in range(len(MAP))]
    for c in configs:
        verify_followup(c)
    output.mkdir(exist_ok=True)
    if (output/"dispatch-claim").exists():
        raise ValueError("This campaign already has a dispatch claim")
    (output/"slurm_log").mkdir(exist_ok=True)
    with (ROOT/"provenance/runs/registry.tsv").open() as registry:
        registered={r["run_id"]:r for r in csv.DictReader(registry,delimiter="\t")}
    with NamedTemporaryFile("w",dir=output,delete=False) as f:
        for c in configs:
            path=Path(c["output"])/"config.json"
            if c["run_id"] in registered:
                reg=registered[c["run_id"]]
                assert reg["status"]=="preflight_verified" and reg["config_sha256"]==sha(path) and json.loads(path.read_bytes())==c
            else:
                register(c,"preflight_verified",create=True)
            print(c["array_index"],c["task"],path,sep="\t",file=f)
    Path(f.name).replace(output/"tasks.tsv")
    print(f"All {len(configs)} follow-up configurations verified at {revision}")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    prepare(a.input,a.output)
