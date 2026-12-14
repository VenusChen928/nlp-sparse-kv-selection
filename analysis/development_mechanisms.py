"""CPU readout of the registered 28-cell panel's saved selection and generation traces."""
import argparse
import csv
import gzip
import json
import runpy
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments/matched_replay"))
from matrix import CELLS, DEV
from preflight import sha
from qualification import check_budget


def e1_readout(rows, labels, scores, predictions):
    counts = Counter()
    full, token, donor_full = [], [], []
    for pos, r in rows.items():
        gold, = {t["expected"] for t in labels[pos]["targets"]}
        donor = set(labels[pos]["donor_values"])
        assert donor and gold not in donor
        pred = predictions[pos]
        mentions_gold = gold in pred
        mentions_donor = any(v in pred for v in donor)
        assert float(mentions_gold) * 100 == scores[pos]
        key = ("mixed" if mentions_donor and mentions_gold else "donor_only" if mentions_donor
               else "target_only" if mentions_gold else "neither")
        counts[key] += 1
        v = r["steps"][0]["visibility"]
        full.append(v["full"])
        token.append(v["mean_token"])
        donor_full.append(v["donor_full"])
    return dict(predictions={k:counts[k] for k in ("target_only","donor_only","mixed","neither")},
                target_full=mean(full), target_token=mean(token), donor_full=mean(donor_full))


def refresh_readout(dynamic, frozen, labels, scores, frozen_scores, predictions, frozen_predictions):
    overlaps = []
    count = Counter()
    for pos, r in dynamic.items():
        steps = r["steps"]
        fixed = frozen[pos]
        assert steps[0]["selection_sha256"] == fixed["steps"][0]["selection_sha256"]
        assert r["tokens"][0] == fixed["tokens"][0]
        transitions = [s["previous_page_overlap"] for s in steps[1:]]
        if transitions:
            overlaps.append(mean(transitions))
        count["items_with_refresh_opportunity"] += bool(transitions)
        if "targets" not in labels[pos]:
            continue
        targets = [t["expected"] for t in labels[pos]["targets"]]
        assert len(targets) == len(set(targets)) == 4
        visible = [s["visibility"]["per_span_full"] for s in steps]
        assert all(len(v)==len(targets) for v in visible)
        dynamic_hits = [t in predictions[pos] for t in targets]
        frozen_hits = [t in frozen_predictions[pos] for t in targets]
        assert sum(dynamic_hits)*25 == scores[pos] and sum(frozen_hits)*25 == frozen_scores[pos]
        for i in range(4):
            count["target_values"] += 1
            initially_absent = visible[0][i] == 0
            later_seen = any(v[i]>0 for v in visible[1:])
            count["no_head_full_at_replay"] += initially_absent
            count["absent_then_full"] += initially_absent and later_seen
            count["absent_then_full_and_output"] += initially_absent and later_seen and dynamic_hits[i]
            count["output_dynamic_only"] += dynamic_hits[i] and not frozen_hits[i]
            count["output_frozen_only"] += frozen_hits[i] and not dynamic_hits[i]
    return dict(first_selection_and_first_token_matches=len(dynamic),
                consecutive_page_overlap_item_mean=mean(overlaps) if overlaps else None, **count)


def native_comparison(cfg, rows, scores, method, official_native, metric):
    task = cfg["task"]
    with (ROOT/f"results/ruler_baselines/predictions/{task}.csv").open() as f:
        native = [r for r in csv.DictReader(f) if int(r["context_length"]) == cfg["length"]]
    assert len(native) == len({r["subset_position"] for r in native}) == 50
    original, differences = [], []
    for row in native:
        pos = int(row["subset_position"])
        assert (int(row["source_index"]),row["input_sha256"]) == (rows[pos]["index"],rows[pos]["input_sha256"])
        score = metric([row[method]],[json.loads(row["references_json"])])
        original.append(score)
        differences.append(scores[pos]-score)
    x, y = mean(original), mean(scores.values())
    assert abs(official_native[task,method]-x)<1e-6
    return dict(task=task,native_method=method,replay_arm=cfg["arms"][0],n=50,
                native_score=x,replay_score=y,replay_minus_native=round(y-x,4),
                improved=sum(d>0 for d in differences),declined=sum(d<0 for d in differences),
                tied=sum(d==0 for d in differences))


def main(table, output, native_output):
    with (ROOT / "provenance/runs/registry.tsv").open() as f:
        registry = {r["run_id"]:r for r in csv.DictReader(f, delimiter="\t")}
    result = dict(e1={}, e2={}, cost_and_budget=[])
    e2_runs, e5_runs = {}, {}
    e1_identity = {}
    native_results = []
    with (ROOT/"results/ruler_baselines/scores_by_task_length.csv").open() as f:
        native_scores = {(r["task"],r["method"]):float(r["ruler_score"]) for r in csv.DictReader(f)
                         if int(r["context_length"])==131072}
    with table.open() as f:
        configs = list(csv.reader(f,delimiter="\t"))
    assert len(configs)==len(CELLS)
    for i, task, path in configs:
        path = Path(path)
        cfg = json.loads(path.read_text())
        run = path.parent
        arm, = cfg["arms"]
        reg = registry[cfg["run_id"]]
        assert reg["config_sha256"]==sha(path) and reg["status"]=="official_scored"
        assert cfg["experiment"]==DEV and (task,arm)==CELLS[int(i)]
        assert cfg["split"]=="RULER_50_development" and cfg["length"]==131072
        with (run/"items.jsonl").open() as f:
            rows = {r["pos"]:r for r in map(json.loads,f)}
        with gzip.open(run/"decoded_labels.jsonl.gz","rt") as f:
            labels = {r["pos"]:r for r in map(json.loads,f)}
        with (run/"official/item_scores.csv").open() as f:
            scores = {int(r["subset_position"]):float(r["official_item_score"]) for r in csv.DictReader(f)}
        with (run/"official/submission.csv").open() as f:
            predictions={}
            for row in csv.DictReader(f):
                rid,p,a = row["ID"].split("/")
                assert (rid,a,row["Task"])==(cfg["run_id"],arm,task)
                predictions[int(p)]=row["Prediction"]
        assert set(scores)==set(rows)==set(labels)==set(predictions)==set(range(50))
        method = {"all_visible":"FullKV","snap_correct":"SnapKV","quest8":"Quest p8","quest16":"Quest p16"}.get(arm)
        if method:
            metric_path = Path(cfg["metric"])
            spec = yaml.safe_load((metric_path.parents[2]/"synthetic.yaml").read_text())[task]
            metric = runpy.run_path(str(metric_path))["TASKS"][spec["task"]]["metric_fn"]
            native_results.append(native_comparison(cfg,rows,scores,method,native_scores,metric))
        widths, totals, underfill, steps, peaks, seconds = [], [], [], 0, [], []
        for pos,r in rows.items():
            assert cfg["input_identities"][str(pos)] == [r["index"],r["input_sha256"]]
            assert labels[pos]["generation_prompt_sha256"]==r["prompt_sha256"]
            check_budget(cfg,r["prompt_tokens"],r)
            for s in r["steps"]:
                if "sparse_layers" in s:
                    widths.append(s["prompt_per_layer_head"])
                    totals.append(s["total_per_layer_head"])
                    underfill.append(s["underfill"])
            steps+=len(r["steps"])
            peaks.append(r["allocated_gib"])
            seconds.append(r["seconds"])
        result["cost_and_budget"].append(dict(task=task,arm=arm,steps=steps,cap_hits=sum(r["cap_hit"] for r in rows.values()),
                    sparse_prompt_range=[min(widths),max(widths)] if widths else None,
                    max_sparse_total=max(totals,default=None),max_underfill=max(underfill,default=None),
                    median_seconds=median(seconds),max_allocated_gib=max(peaks)))
        if task=="niah_multikey_2" and arm.startswith("snap_"):
            result["e1"][arm]=e1_readout(rows,labels,scores,predictions)
            identity = {pos:tuple(json.dumps(labels[pos][key],sort_keys=True)
                            for key in ("donor_values","donor_key","scoring_branch_start","suffix_lengths",
                                        "protected_start","protected_stop","generation_prompt_sha256"))
                        for pos in rows}
            if e1_identity:
                assert identity == e1_identity
            e1_identity = identity
        if task in ("niah_multivalue","qa_1") and arm in ("quest8","quest_frozen"):
            e2_runs[task,arm]=rows,labels,scores,predictions
        if task=="niah_multikey_3" and arm in ("snap_correct","snap_gold","snap_random"):
            e5_runs[arm] = {p:(scores[p],r["steps"][0]["visibility"]["full"]) for p,r in rows.items()}
    for t in ("niah_multivalue","qa_1"):
        d,l,s,p = e2_runs[t,"quest8"]
        f,_,fs,fp = e2_runs[t,"quest_frozen"]
        result["e2"][t]=refresh_readout(d,f,l,s,fs,p,fp)
    original,gold,random = [e5_runs[a] for a in ("snap_correct","snap_gold","snap_random")]
    result["e5"]=dict(original_errors=sum(s==0 for s,v in original.values()),
                     rescued_gold=[i for i,(s,v) in original.items() if s==0 and gold[i][0]==100],
                     regressed_gold=[i for i,(s,v) in original.items() if s==100 and gold[i][0]==0],
                     rescued_random=[i for i,(s,v) in original.items() if s==0 and random[i][0]==100],
                     gold_full_all_heads=sum(v==1 for s,v in gold.values()),
                     gold_full_still_wrong=[i for i,(s,v) in gold.items() if v==1 and s==0])
    with output.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    with native_output.open("x", newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(native_results[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(native_results)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--table",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--native-output",type=Path,required=True)
    args=p.parse_args()
    main(args.table,args.output,args.native_output)
