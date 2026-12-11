"""Verify old gold masks, bound QA prefix coverage and fit the two new gold selections."""
import argparse
from bisect import bisect_left, bisect_right
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from transformers import AutoTokenizer
from campaign import ROOT, MK3, sha
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"src/native")]
from kv_selection.evidence import ids_hash, MODE, NEEDLE, QUESTION_KEY
from kv_selection.posthoc_masks import common_mask, positions, summarize_prefix, whole_from_value
from context_routing.oracle_ceiling.common.evidence import build_evidence_bundle, _document_blocks
from RULER.pred_pipeline.inference import build_ruler_prompt


def records(path):
    with path.open() as f:
        return {r["pos"]:r for r in map(json.loads,f)}


def saved(path):
    return {line.split(maxsplit=1)[1]:line.split()[0] for line in (path/"retained.sha256").read_text().splitlines()}


def qa_bounds(row, distractor_spans, fraction, cut):
    """Count prefix/head slots consistent with the old aggregate distractor count."""
    n, heads, end, width = row["n"], 36*32, row["prefix_end"], row["snap_width"]
    mandatory = np.zeros(n,dtype=bool)
    mandatory[positions([*row["gold_spans"],(n-32,n)])] = True
    dist = np.zeros(n,dtype=bool)
    for a,b in distractor_spans:
        dist[a:b] = True
    dist[positions(row["gold_spans"])] = False
    elig = (np.arange(n)<cut) & ~mandatory
    pre = np.arange(n)<end
    selected_d = round(fraction*heads*width)
    assert abs(fraction*heads*width-selected_d)<1e-4
    lo = hi = int(np.count_nonzero(mandatory & pre)*heads)
    for group, total in ((dist,selected_d),(~dist,heads*width-selected_d)):
        unknown = total - heads*np.count_nonzero(mandatory & group)
        assert 0 <= unknown <= heads*np.count_nonzero(elig & group)
        lo += max(0,unknown-heads*np.count_nonzero(elig & group & ~pre))
        hi += min(unknown,heads*np.count_nonzero(elig & group & pre))
    return int(lo),int(hi)


def audit(data, runs, out):
    qa_name="dev-e5qa-20261210a-qa_1-snap_gold-s0"
    needle_name="dev-e5needle-20261210a-niah_multikey_3-snap_gold_needle"
    repeat_name=needle_name.removesuffix("_needle")
    qa_meta, = [r for r in json.loads((ROOT/"results/gold_evidence/qa1-restoration/provenance.json").read_text())["runs"] if r["run_id"]==qa_name]
    needle_meta=json.loads((ROOT/"results/gold_evidence/multikey3-needle/summary.json").read_text())["runs"]
    for name in (repeat_name,needle_name):
        assert sha(runs/name/"retained.sha256")==needle_meta[name]["retained_sha256"]
    repeat_hashes=saved(runs/repeat_name)
    fit=list(csv.DictReader((ROOT/"results/gold_evidence/multikey3-sentence-fit.csv").open()))
    qa_fit=list(csv.DictReader((ROOT/"results/gold_evidence/qa1-document-fit.csv").open()))
    oracle={int(r["subset_position"]):int(r["visible_prompt_tokens"]) for r in csv.DictReader((ROOT/"results/gold_evidence/paired-audit/mask-items.csv").open()) if r["task"]=="qa_1" and r["length"]=="131072"}
    result={}
    for task, name in (("qa_1",qa_name),(MK3,needle_name)):
        qa=task=="qa_1"
        folder=runs/name
        cfg=json.loads((folder/"config.json").read_bytes())
        assert sha(folder/"config.json")== (qa_meta if qa else needle_meta[name])["config_sha256"]
        assert sha(folder/"items.jsonl")== (qa_meta["traces_sha256"] if qa else saved(folder)["items.jsonl"])
        assert cfg["data_root"]==str(data) and cfg["split"]=="RULER_50_development"
        source=data/task/"131072.jsonl"
        assert sha(source)==cfg["data_sha256"]
        tok=AutoTokenizer.from_pretrained(cfg["model_root"],local_files_only=True)
        traces=records(folder/"items.jsonl")
        result[task]=[]
        with source.open() as f:
            for p,src in enumerate(map(json.loads,f)):
                r=traces[p]
                trace=r["steps"][0]
                assert all((s["prompt_per_layer_head"],s["sparse_layers"],s["query_heads"])==(1920,36,32) for s in r["steps"])
                prompt,_=build_ruler_prompt(tok,src,MODE)
                text=src["input"]
                off=prompt.index(text)
                encoded=tok(prompt,add_special_tokens=False,return_offsets_mapping=True)
                assert ids_hash(encoded.input_ids)==r["prompt_sha256"]
                starts,ends=zip(*encoded.offset_mapping)
                n=len(starts)
                assert n==r["prompt_tokens"] and cfg["input_identities"][str(p)]==[src["index"],r["input_sha256"]]
                def span(lo,hi):
                    return [bisect_right(ends,off+lo),bisect_left(starts,off+hi)]
                if qa:
                    bundle=build_evidence_bundle(task,src,Path(cfg["qa_root"]))
                    assert bundle.structurally_valid and trace["visibility"]["full"]==1
                    left,right=bundle.context_span
                    gold=[span(a,b) for a,b in bundle.evidence_spans]
                else:
                    left,right=text.index("\n")+1,text.rindex("\nWhat ")
                    key,=QUESTION_KEY.findall(text[right:])
                    match,=[m for m in NEEDLE.finditer(text,left,right) if m[1]==key]
                    gold=[span(*match.span())]
                    assert gold==[[int(fit[p]["sentence_start"]),int(fit[p]["sentence_end"])]] and r["prompt_sha256"]==fit[p]["prompt_sha256"]
                # Include every tokenizer interval overlapping the rendered prefix. A crossing
                # token belongs to the fixed set, also when it touches the first document.
                prefix=bisect_left(starts,off+left)
                context_end=bisect_left(starts,off+right)
                # Replay defines the cut before the question and outside the protected tail.
                from quest.common.prompt_partition import find_ruler_question_marker
                marker,_=find_ruler_question_marker(prompt,task)
                cut=min(bisect_right(ends,marker),n-32)
                row=dict(pos=p,task_code=int(not qa),n=n,cut=cut,prefix_end=prefix,context_end=context_end,
                         gold_spans=gold,snap_width=trace["prompt_per_layer_head"],snap_selection_sha256=trace["selection_sha256"],
                         input_sha256=r["input_sha256"],prompt_sha256=r["prompt_sha256"])
                fixed=common_mask(row)
                row.update(gold_count=len(positions(gold)),fixed_count=len(fixed))
                assert len(fixed)<=1920 and context_end-prefix-len(fixed)>=1920-len(fixed)
                if qa:
                    assert row["gold_count"]==int(qa_fit[p]["gold_tokens"])
                    docs=_document_blocks(text)[0]
                    distract=[span(*d["block_span"]) for d in docs if d["block_span"] not in bundle.evidence_spans]
                    low,high=qa_bounds(row,distract,trace["visibility"]["distractor_fraction_of_visible_prompt"],cut)
                    row.update(prefix_hits_low=low,prefix_hits_high=high)
                    oracle_ids=positions([*gold,(0,prefix),(bisect_right(ends,off+right),n)])
                    assert len(oracle_ids)==oracle[p]
                    row.update(oracle_only=len(np.setdiff1d(oracle_ids,fixed)),new_only=len(np.setdiff1d(fixed,oracle_ids)))
                else:
                    rel=f"visibility/{p:02}.npz"
                    assert sha(runs/repeat_name/rel)==repeat_hashes[rel]
                    with np.load(runs/repeat_name/rel) as arc:
                        value=arc["first_original_position_ids"]
                    final=whole_from_value(value,*gold[0],cut)
                    assert hashlib.sha256(final.astype("<i4").tobytes()).hexdigest()==trace["selection_sha256"]
                    assert (final[:,:,-32:]==np.arange(n-32,n)).all()
                    hits,full,sink=summarize_prefix(final,prefix)
                    row.update(prefix_hits_low=hits,prefix_hits_high=hits,prefix_full_heads=full,sink_heads=sink)
                result[task].append(row)
        assert len(result[task])==50
        print(task, "completed 50 historical mask checks",flush=True)
    with out.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("input","runs","output"): p.add_argument("--"+k,required=True,type=Path)
    a=p.parse_args()
    audit(a.input,a.runs,a.output)
