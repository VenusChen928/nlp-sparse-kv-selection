"""Join official item scores for the historical oracle, native baselines and available replay anchors."""
import argparse
import hashlib
import json
import runpy
from pathlib import Path

import numpy as np
import yaml

from export_ruler_baselines import BASELINES
from matched_development import ROOT, sha, write_table
from verify_ruler_baselines import csv_rows


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def lines(path):
    with path.open() as f:
        return list(map(json.loads, f))


def compare(task, length, method, run_id, reference, ref_run, ref, scores, examples, pairs, hashes):
    binary=task.startswith("qa_")
    labels=(("both_wrong","method_only_correct"),("method_only_wrong","both_correct"))
    categories = ("both_wrong","method_only_correct","method_only_wrong","both_correct","higher","lower","equal")
    groups = {k:[] for k in (categories[:4] if binary else categories[4:])}
    for p,(a,b) in enumerate(zip(ref,scores,strict=True)):
        if binary:
            assert {a,b} <= {0,100}
            key=labels[int(a==100)][int(b==100)]
        else:
            key="higher" if b>a else "lower" if b<a else "equal"
        groups[key].append(p)
        pairs.append(dict(task=task,length=length,subset_position=p,input_sha256=hashes[p],method=method,
                          reference=reference,category=key,method_score=b,reference_score=a,score_difference=b-a))
    for key,positions in groups.items():
        for p in positions[:2]:
            examples.append(dict(task=task,length=length,method=method,reference=reference,category=key,
                                 subset_position=p,reference_score=ref[p],method_score=scores[p]))
    delta=np.asarray(scores)-np.asarray(ref)
    assert len(delta)==50 and sum(map(len,groups.values()))==50
    lo=hi=""
    if not binary:
        draws=np.random.default_rng(42).choice(delta,size=(10000,len(delta)),replace=True).mean(axis=1)
        lo,hi=np.quantile(draws,[.025,.975])
    return dict(task=task,length=length,method=method,run_id=run_id,reference=reference,reference_run=ref_run,
                n=len(delta),mean_score=round(float(np.mean(scores)),2),reference_mean=np.mean(ref),
                protocol="historical oracle diagnostic" if method.startswith("gold_") else "native sparse access",
                comparison="binary" if binary else "partial credit",
                **{k:len(groups[k]) if k in groups else "" for k in categories},
                mean_difference=np.mean(delta),ci95_low=lo,ci95_high=hi)


def analyze(legacy,out):
    panel_file=ROOT/"src/native/context_routing/oracle_ceiling/analysis/official_eval/panels/oracle_panel_v1.json"
    panel=json.loads(panel_file.read_bytes())
    manifest=ROOT/"provenance/ruler50_manifest.json"
    cells={(c["dataset"],c["context_length"]):c for c in json.loads(manifest.read_bytes())["files"]}
    upstream=json.loads((ROOT/"provenance/upstream.json").read_bytes())
    pins={r["use"]:r for r in upstream["files"]}
    constants=ROOT/"src/native"/pins["official_metric"]["path"]
    assert sha(constants)==pins["official_metric"]["sha256"]
    metrics=runpy.run_path(str(constants))["TASKS"]
    spec=yaml.safe_load((constants.parents[2]/"synthetic.yaml").read_text())
    base=ROOT/"results/ruler_baselines"
    means={(r["task"],int(r["context_length"]),r["method"]):float(r["ruler_score"]) for r in csv_rows(base/"scores_by_task_length.csv")}
    ids={m:Path(pins[k]["path"]).parent.name for m,k in BASELINES.items()}
    summary=legacy/pins["gold_mask_reprefill_diagnostic"]["path"]
    assert sha(summary)==pins["gold_mask_reprefill_diagnostic"]["sha256"]
    expected={(r["task"],r["context_length"]):r for r in json.loads(summary.with_suffix(".json").read_bytes())["score_table"]}
    prov={r["run_id"]:r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"]}
    paths={str(p):sha(p) for p in (manifest,panel_file,summary,summary.with_suffix(".json"))}
    for run in ids.values():
        path=ROOT/"provenance/native_configs"/(run+".config.jsonl")
        paths[str(path)]=sha(path)
    counts,examples,budgets,items,audit,pairs=[],[],[],[],[],[]
    for task in ("qa_1","qa_2","cwe","fwe"):
        metric=metrics[spec[task]["task"]]["metric_fn"]
        pred=base/"predictions"/f"{task}.csv"
        paths[str(pred)]=sha(pred)
        for length in (65536,131072):
            c=cells[task,length]
            data=legacy/c["output_path"]
            assert sha(data)==c["output_sha256"]
            rows=lines(data)
            src=sorted((r for r in csv_rows(pred) if int(r["context_length"])==length),key=lambda r:int(r["subset_position"]))
            assert len(src)==len(rows)==50
            hashes=[digest(r["input"]) for r in rows]
            for p,(s,r) in enumerate(zip(rows,src)):
                assert (p,s["index"],hashes[p],c["source_positions"][p],s["outputs"])==(int(r["subset_position"]),int(r["source_index"]),r["input_sha256"],int(r["official_pool_position"]),json.loads(r["references_json"]))
            values={m:[metric([r[m]],[s["outputs"]]) for r,s in zip(src,rows)] for m in BASELINES}
            name="native FullKV"
            ref_run=ids["FullKV"]
            ref=values["FullKV"]
            for m,v in values.items():
                assert abs(np.mean(v)-means[task,length,m])<.012
                if m!="FullKV":
                    counts.append(compare(task,length,m,ids[m],name,ref_run,ref,v,examples,pairs,hashes))
            if task=="fwe":
                continue
            if length==131072 and task in ("qa_1","cwe"):
                name="all-visible replay"
                ref_run=f"dev-matched-20261209a-{task}-all_visible"
                folder=ROOT/"artifacts"/ref_run
                cfg=json.loads((folder/"config.json").read_bytes())
                score_file=folder/"official/item_scores.csv"
                assert sha(score_file)==prov[ref_run]["item_scores_sha256"] and sha(folder/"config.json")==prov[ref_run]["config_sha256"]
                assert cfg["array_index"]=={"cwe":12,"qa_1":15}[task] and all(cfg["input_identities"][str(p)]==[r["index"],hashes[p]] for p,r in enumerate(rows))
                ref=[float(r["official_item_score"]) for r in sorted(csv_rows(score_file),key=lambda r:int(r["subset_position"]))]
            for mech in panel["mechanisms"]:
                m,run=mech["name"],mech["run_id"]
                case=legacy/mech["results_root"]/task/run/str(length)/f"{m}.jsonl"
                ev=legacy/mech["official_eval_root"]/str(length)
                exported=ev/f"{task}.jsonl"
                for path in (case,case.parents[1]/"run_config.json",exported,ev/"submission.csv"):
                    paths[str(path)]=sha(path)
                raw={r["source_row_position"]:r for r in lines(case)}
                export={r["others"]["source_row_position"]:r for r in lines(exported)}
                scores={r["ID"]:r["Prediction"] for r in csv_rows(ev/"submission.csv") if r["Task"]==task}
                assert len(scores)==len(raw)==len(export)==50
                v,visible=[],[]
                for p,row in enumerate(rows):
                    orig,ex=raw[p],export[p]
                    row_hash=digest(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":")))
                    match=(orig["run_id"]==run and orig["status"]=="ok" and orig["index"]==ex["index"]==row["index"]
                           and hashes[p]==digest(ex["input"]) and row_hash==orig["source_row_sha256"] and ex["outputs"]==row["outputs"])
                    audit.append(dict(task=task,length=length,mechanism=m,subset_position=p,input_sha256=hashes[p],match=match))
                    if not match:
                        raise ValueError(f"Identity mismatch: {task}/{length}/{m}/{p}")
                    value=metric([scores[ex["others"]["id"]]],[row["outputs"]])
                    v.append(value)
                    if m=="gold_inplace_mask":
                        visible.append(orig["visible_prompt_tokens"])
                        items.append(dict(task=task,length=length,subset_position=p,input_sha256=hashes[p],
                                          visible_prompt_tokens=visible[-1],oracle_score=value,reference=name,fullkv_score=ref[p]))
                assert abs(np.mean(v)-expected[task,length][m])<.012
                counts.append(compare(task,length,m,run,name,ref_run,ref,v,examples,pairs,hashes))
                if visible:
                    budgets.append(dict(task=task,length=length,n=50,median=np.median(visible),maximum=max(visible),
                                        above_1920=sum(x>1920 for x in visible),max_subset_position=int(np.argmax(visible))))
    out.mkdir(parents=True,exist_ok=False)
    for file,records in (("paired-counts",counts),("paired-items",pairs),("examples",examples),("mask-token-counts",budgets),("mask-items",items),("identity-audit",audit)):
        write_table(out/(file+".csv"),records)
    (out/"provenance.json").write_text(json.dumps(dict(split="RULER_50_development",panel=panel["panel_id"],
                       upstream_source_pin=upstream["upstream_commit"],native_run_ids=ids,
                       replay_anchors=[prov[f"dev-matched-20261209a-{t}-all_visible"] for t in ("qa_1","cwe")],
                       inputs=paths),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--legacy",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    analyze(a.legacy,a.output)
