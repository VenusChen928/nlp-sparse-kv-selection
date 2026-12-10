"""Descriptive, item-paired CPU readouts from retained development traces and official predictions."""
import argparse
import csv
import gzip
import json
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from os.path import commonprefix
from pathlib import Path

import numpy as np

from classify_native_failures import evidence, NUMBER, UUID
from matched_development import ROOT, sha, write_table
from verify_ruler_baselines import csv_rows


def target_widths(row,tok,prompt_hash):
    from kv_selection.evidence import ids_hash
    from RULER.pred_pipeline.inference import build_ruler_prompt
    from context_routing.oracle_ceiling.common.evidence import _CWE_ENTRY
    prompt,_=build_ruler_prompt(tok,row,"chat_with_answer_prefix")
    encoded=tok(prompt,add_special_tokens=False,return_offsets_mapping=True)
    assert ids_hash(encoded.input_ids)==prompt_hash
    start=prompt.index(row["input"])
    begins,ends=zip(*encoded.offset_mapping)
    widths={w.casefold():[] for w in row["outputs"]}
    for match in _CWE_ENTRY.finditer(row["input"]):
        word=match.group(2).casefold()
        if word in widths:
            a,b=match.span(2)
            widths[word].append(bisect_left(begins,start+b)-bisect_right(ends,start+a))
    assert any(widths.values())
    return widths


def missed_visibility(measures,widths,word):
    total=sum(map(len,widths.values()))
    count=len(widths[word.casefold()])
    if not count:
        return "no labeled occurrence for this reference"
    single=widths[word.casefold()].count(1)
    # The log dropped per-occurrence fractions for long span lists. A complete
    # single-token span in the union must be present in an individual head.
    incomplete=min(total-round(s["union_full"]*total) for s in measures)
    if incomplete < single or any(max(s["per_layer"])*total > total-count+1e-8 for s in measures):
        return "at least one complete occurrence in one head"
    if all(s["mean_token"]==0 for s in measures):
        return "no target token visible"
    if all(s["full"]==0 for s in measures):
        return "no head has a complete occurrence"
    if incomplete < count:
        return "complete occurrence in union; individual head unresolved"
    return "word-specific visibility unresolved"


def loaded(task,arm,runs,prov):
    rid=f"dev-matched-20261209a-{task}-{arm}"
    run=runs/rid
    cfg=json.loads((run/"config.json").read_bytes())
    meta=prov[rid]
    assert cfg["task"]==task and cfg["arms"]==[arm] and cfg["split"]=="RULER_50_development"
    assert cfg["manifest_sha256"]==meta["manifest_sha256"] and cfg["code_revision"]==meta["code_revision"]
    assert sha(run/"config.json")==meta["config_sha256"] and sha(run/"items.jsonl")==meta["traces_sha256"]
    assert sha(run/"official/item_scores.csv")==meta["item_scores_sha256"]
    retained=dict(line.split(maxsplit=1)[::-1] for line in (run/"retained.sha256").read_text().splitlines())
    for name in ("official/submission.csv","decoded_labels.jsonl.gz"):
        assert sha(run/name)==retained[name]
    with (run/"items.jsonl").open() as f:
        items={r["pos"]:r for r in map(json.loads,f)}
    with gzip.open(run/"decoded_labels.jsonl.gz","rt") as f:
        labels={r["pos"]:r for r in map(json.loads,f)}
    file=Path(cfg["data_root"])/task/"131072.jsonl"
    assert sha(file)==meta["data_sha256"]
    with file.open() as f:
        source=list(map(json.loads,f))
    preds={int(r["ID"].split("/")[-2]):r["Prediction"] for r in csv_rows(run/"official/submission.csv")}
    scores={int(r["subset_position"]):float(r["official_item_score"]) for r in csv_rows(run/"official/item_scores.csv")}
    assert set(items)==set(labels)==set(scores)==set(preds)==set(range(50))
    for p,r in items.items():
        assert [r["index"],r["input_sha256"]]==cfg["input_identities"][str(p)] and r["prompt_sha256"]==labels[p]["generation_prompt_sha256"]
        assert r["index"]==source[p]["index"]
    return items,labels,source,preds,scores


def gold_forms(root,output):
    task,arm="niah_multikey_3","snap_gold"
    prov={r["run_id"]:r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"]}
    _,_,source,preds,scores=loaded(task,arm,root,prov)
    forms=[]
    for pos,pred in preds.items():
        if scores[pos]!=0:
            continue
        values=evidence(task,source[pos])["donors"]
        text=pred.casefold()
        forms.append(dict(task=task,length=131072,subset_position=pos,
                          any_distractor_value=any(v in text for v in values),
                          any_distractor_key=any(v in text for v in set(values.values())),
                          any_well_formed_uuid=bool(UUID.search(text))))
    assert len(forms)==43
    write_table(output/"e5-output-forms.csv",forms)


def run_analysis(root,output):
    prov={r["run_id"]:r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"]}
    error_ids={int(r["subset_position"]):r for r in csv_rows(ROOT/"results/failure_analysis/single3_snap_uuid_errors.csv")}
    assert len(error_ids)==48
    details, errors, missed, pairs = [],[],[],[]
    observed={}
    by_run={}
    widths_by_pos={}
    tok=None
    for task,arm in (("qa_1","snap_correct"),("qa_1","quest8"),("cwe","snap_correct"),("cwe","quest8"),
                     ("niah_multikey_3","snap_gold"),("niah_multikey_2","snap_mismatched"),("niah_multivalue","quest8"),
                     ("niah_multivalue","quest_frozen"),("niah_single_3","snap_correct"),("niah_single_3","quest8"),
                     ("niah_multikey_3","quest8"),("niah_multikey_3","quest16")):
        items,labels,source,pred,score=loaded(task,arm,root,prov)
        by_run[task,arm]=prov[f"dev-matched-20261209a-{task}-{arm}"]
        for p,r in items.items():
            if task=="niah_single_3" and p not in error_ids:
                continue
            if task=="niah_single_3":
                assert error_ids[p]["input_sha256"]==r["input_sha256"]
            row=source[p]
            v=[s["visibility"] for s in r["steps"] if "visibility" in s]
            ident=dict(task=task,length=131072,subset_position=p,input_sha256=r["input_sha256"])
            item=dict(**ident,arm=arm,prompt_sha256=r["prompt_sha256"],official_score=score[p],first_full=v[0]["full"],
                      step_mean_full=float(np.mean([s["full"] for s in v])),
                      first_mean_token=v[0]["mean_token"],step_mean_token=float(np.mean([s["mean_token"] for s in v])),
                      first_exposure=v[0]["distractor_fraction_of_visible_prompt"],
                      step_mean_exposure=float(np.mean([s["distractor_fraction_of_visible_prompt"] for s in v])))
            details.append(item)
            observed[task,arm,p]=item
            if task=="cwe":
                if tok is None:
                    from transformers import AutoTokenizer
                    cfg=json.loads((root/f"dev-matched-20261209a-{task}-{arm}"/"config.json").read_bytes())
                    tok=AutoTokenizer.from_pretrained(cfg["tokenizer_root"],local_files_only=True)
                if p not in widths_by_pos:
                    widths_by_pos[p]=target_widths(row,tok,r["prompt_sha256"])
                refs=row["outputs"]
                absent=[w for w in refs if w.lower() not in pred[p].lower()]
                assert abs(100*(1-len(absent)/len(refs))-score[p])<.011
                # Complete absence and saturation identify outcomes for every occurrence.
                # Mixed aggregate coverage cannot identify an individual missed word.
                for word in absent:
                    missed.append(dict(**ident,arm=arm,missed_word=word,
                                       first_step=missed_visibility(v[:1],widths_by_pos[p],word),
                                       any_step=missed_visibility(v,widths_by_pos[p],word)))
            if arm=="snap_gold" and score[p]==0:
                ev=evidence(task,row)
                first=pred[p].strip().splitlines()[0] if pred[p].strip() else ""
                answer=re.search(r"[0-9a-f]{4,}(?:-[0-9a-f]+)*",first,re.I)
                lead=answer[0].lower() if answer else ""
                prefix=commonprefix([lead,row["outputs"][0].lower()])
                digits=len(prefix.replace("-",""))
                matches=UUID.findall(first)
                is_distractor=bool(matches and matches[0].lower() in ev["donors"])
                cat="distractor UUID" if is_distractor else "gold prefix" if digits>=4 else "other"
                errors.append(dict(**ident,arm=arm,category=cat,prefix_digits=digits,prediction=pred[p][:180]))
            if arm=="snap_mismatched" and not any(s in pred[p] for s in labels[p]["donor_values"]):
                ev=evidence(task,row)
                vals=NUMBER.findall(pred[p])
                if any(s in ev["donors"] for s in vals):
                    cat="other needle value"
                elif vals:
                    cat="seven-digit value absent from labeled needles"
                elif re.search(r"\d",pred[p]):
                    cat="digits without a complete seven-digit value"
                else:
                    cat="text without digits" if pred[p].strip() else "empty"
                errors.append(dict(**ident,arm=arm,category=cat,prefix_digits="",prediction=pred[p][:180]))
    def summarize(task,arm,cohort,predicate):
        vals=[r for r in details if r["task"]==task and r["arm"]==arm and predicate(r)]
        assert vals
        rec=dict(task=task,length=131072,arm=arm,cohort=cohort,n=len(vals))
        for field in ("first_full","step_mean_full","first_mean_token","step_mean_token"):
            q=np.percentile([100*v[field] for v in vals],[25,50,75])
            rec.update({f"{field}_{k}_pct":float(x) for k,x in zip(("q1","median","q3"),q)})
        rec["example_positions"]=",".join(str(r["subset_position"]) for r in vals[:2])
        return rec
    summaries=[]
    for task,arm,cohort in (("qa_1","snap_correct","wrong"),("qa_1","quest8","wrong"),
                            ("niah_multivalue","quest8","all"),("niah_multivalue","quest_frozen","all"),
                            ("niah_single_3","snap_correct","48 native errors"),("niah_single_3","quest8","48 native errors"),
                            ("niah_multikey_3","snap_gold","all"),("niah_multikey_3","snap_gold","wrong")):
        summaries.append(summarize(task,arm,cohort,lambda r:cohort!="wrong" or r["official_score"]==0))
    for p in range(50):
        a,b=[observed["niah_multikey_3",arm,p] for arm in ("quest8","quest16")]
        assert (a["input_sha256"],a["prompt_sha256"])==(b["input_sha256"],b["prompt_sha256"])
        row=dict(task=a["task"],length=131072,subset_position=p,input_sha256=a["input_sha256"])
        for tag,r in (("p8",a),("p16",b)):
            row.update({tag+"_"+k:r[k] for k in ("official_score","first_full","step_mean_full","first_exposure","step_mean_exposure")})
        pairs.append(row)
    for p in error_ids:
        a,b=[observed["niah_single_3",arm,p] for arm in ("snap_correct","quest8")]
        assert (a["input_sha256"],a["prompt_sha256"])==(b["input_sha256"],b["prompt_sha256"])
    win=np.array([r["p8_official_score"]>r["p16_official_score"] for r in pairs])
    assert win.sum()==19
    associations=[]
    for field in ("first_exposure","first_full","step_mean_exposure","step_mean_full"):
        delta=np.array([r["p8_"+field]-r["p16_"+field] for r in pairs])
        associations.append(dict(task="niah_multikey_3",length=131072,metric=field,delta="p8 minus p16",
                                 median_win=float(np.median(delta[win])),median_other=float(np.median(delta[~win])),
                                 lower_in_wins=int((delta[win]<0).sum()),higher_in_wins=int((delta[win]>0).sum()),
                                 correlation_p8_only_win=float(np.corrcoef(delta,win)[0,1])))
    assert Counter(r["arm"] for r in errors)=={"snap_gold":43,"snap_mismatched":48}
    counts=[]
    for arm,cat in sorted({(r["arm"],r["category"]) for r in errors}):
        selected=[r for r in errors if r["arm"]==arm and r["category"]==cat]
        counts.append(dict(task=selected[0]["task"],length=131072,arm=arm,category=cat,n=len(selected),
                           example_positions=",".join(str(r["subset_position"]) for r in selected[:2])))
    word_counts=[]
    for arm in ("snap_correct","quest8"):
        for stage in ("first_step","any_step"):
            cases=defaultdict(list)
            for r in missed:
                if r["arm"]==arm:
                    cases[r[stage]].append(r)
            for status,examples in cases.items():
                word_counts.append(dict(task="cwe",length=131072,arm=arm,stage=stage,status=status,
                                        missing_word_item_pairs=len(examples),
                                        example_position_words=", ".join(f"{r['subset_position']} {r['missed_word']}" for r in examples[:2])))
    output.mkdir(parents=True,exist_ok=False)
    for name,rows in (("visibility",summaries),("visibility-items",details),("error-types",counts),("error-items",errors),
                      ("cwe-missed",missed),("cwe-visibility-counts",word_counts),
                      ("e3-paired-items",pairs),("e3-associations",associations)):
        write_table(output/(name+".csv"),rows)
    (output/"provenance.json").write_text(json.dumps(list(by_run.values()),indent=2)+"\n")
    gold_forms(root,output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    run_analysis(a.runs,a.output)
