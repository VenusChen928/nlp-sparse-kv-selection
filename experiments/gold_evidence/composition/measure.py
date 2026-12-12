"""Reconstruct the five archived selections and measure filler in prompt coordinates."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT/"src"), str(ROOT/"src/native")]
from experiments.gold_evidence.final_prefix.masks import masks
from kv_selection.posthoc_masks import common_mask, selection

ARMS = ("Original", "Snap+Gold", "Snap+Gold+prefix", "G+Random", "G-only")
MK = "niah_multikey_3"
MEASURES = {MK: ("distractor_fraction","complete_sentences","complete_values","mean_run"),
            "qa_1": ("distinct_documents","bm25_top5_fraction","mean_run")}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def bm25(blocks, question):
    documents = [Counter(b["content"].lower().split()) for b in blocks]
    lengths = np.array([sum(d.values()) for d in documents])
    scores = np.zeros(len(documents))
    for word in question.lower().split():
        tf = np.array([d[word] for d in documents])
        df = np.count_nonzero(tf)
        idf = np.log1p((len(documents)-df+0.5)/(df+0.5))
        scores += idf * tf * 2.2 / (tf + 1.2*(0.25+0.75*lengths/lengths.mean()))
    return np.argsort(-scores, kind="stable")[:5]


def annotation(task, row, src, tokenizer):
    from kv_selection.evidence import MODE, NEEDLE, ids_hash, build_ruler_prompt
    from context_routing.oracle_ceiling.common.evidence import _document_blocks, _question_from_input
    prompt, _ = build_ruler_prompt(tokenizer, src, MODE)
    enc = tokenizer(prompt, add_special_tokens=False, return_offsets_mapping=True)
    assert ids_hash(enc.input_ids) == row["prompt_sha256"]
    starts, ends = zip(*enc.offset_mapping)
    text = src["input"]
    offset = prompt.index(text)

    def span(a,b):
        return (bisect_right(ends, offset+a), bisect_left(starts, offset+b))

    gold, = map(tuple, row["gold_spans"])
    region = np.zeros(row["n"], bool)
    if task == MK:
        matches = list(NEEDLE.finditer(text, text.index("\n")+1, text.rindex("\nWhat ")))
        assert sum(span(*m.span()) == gold for m in matches) == 1
        distractors = [m for m in matches if span(*m.span()) != gold]
        for m in distractors:
            for group in (1,2):
                a,b = span(*m.span(group))
                region[a:b] = True
        intervals = [np.asarray([span(*m.span(g)) for m in distractors]) for g in (0,2)]
    else:
        blocks = _document_blocks(text)[0]
        assert sum(span(*b["block_span"]) == gold for b in blocks) == 1
        other = [b for b in blocks if span(*b["block_span"]) != gold]
        docs = np.asarray([span(*b["block_span"]) for b in other])
        for a,b in docs[bm25(other, _question_from_input(text))]:
            region[a:b] = True
        intervals = [docs]
    return region, intervals


def measure(ids, fixed, region, intervals, task):
    # Mask fixed positions with a sentinel after the last original position.
    # Sorting preserves contiguous runs and permits interval coverage via binary search.
    available = ~fixed[ids]
    sizes = available.sum(axis=1)
    if not sizes.any():
        return ([np.nan,0,0,np.nan] if task == MK else [0,np.nan,np.nan])
    assert np.all(sizes > 0)
    frac = ((region[ids] & available).sum(axis=1)/sizes).mean()
    sentinel = len(region)+1
    ordered = np.sort(np.where(available, ids, sentinel), axis=1)
    starts = (np.diff(ordered,axis=1)>1) & (ordered[:,1:] < sentinel)
    run = (sizes/(1+starts.sum(axis=1))).mean()
    counts = []
    for spans in intervals:
        hit = []
        for head in ordered:
            bounds = np.searchsorted(head, spans)
            visible = bounds[:,1] - bounds[:,0]
            hit.append(np.count_nonzero(visible == spans[:,1]-spans[:,0] if task == MK else visible>0))
        counts.append(np.mean(hit))
    return [frac,*counts,run] if task == MK else [*counts,frac,run]


def sources(root, task, cert):
    r = ROOT/"results"
    ids = [f"dev-matched-20261209a-{task}-snap_correct",
           f"dev-e5fix-20261211-{task}-snap_gold"+("_needle" if task==MK else ""),
           f"dev-rq3prefix-20261212-{task}-snap_gold_corrected_prefix",
           *[f"dev-posthoc-20261211-{task}-snap_g_{s}" for s in ("random","only")]]
    post = read(r/"posthoc/provenance.json")["runs"]
    lists = [read(r/"matched_development/provenance.json")["runs"],
             read(r/"gold_evidence/correction/diagnostics/run-sources.json"),
             read(r/"gold_evidence/final-prefix/run-sources.json"), post, post]
    records = []
    for rid, manifest in zip(ids, lists, strict=True):
        meta, = (x for x in manifest if x["run_id"] == rid)
        folder = root/rid
        hashes = meta.get("retained_files", {})
        for name, expected in [("config.json",meta["config_sha256"]),
                               ("items.jsonl",hashes.get("items.jsonl") or meta.get("trace_sha256") or meta.get("traces_sha256")),
                               ("official/item_scores.csv",hashes.get("official/item_scores.csv") or meta.get("item_scores_sha256"))]:
            assert sha(folder/name) == expected, (rid,name)
        if "mask_certificate_sha256" in meta:
            assert sha(cert) == meta["mask_certificate_sha256"]
        with (folder/"items.jsonl").open() as f:
            traces = {t["pos"]:(t["input_sha256"],t["prompt_sha256"],t["steps"][0]["selection_sha256"]) for t in map(json.loads,f)}
        with (folder/"official/item_scores.csv").open() as f:
            scores = {int(t["subset_position"]):float(t["official_item_score"]) for t in csv.DictReader(f)}
        assert set(traces)==set(scores)==set(range(50))
        records.append((rid,traces,scores))
    return records


def main(args):
    from transformers import AutoTokenizer
    cert = ROOT/"results/gold_evidence/final-prefix/mask-certificates.json"
    tokenizer = AutoTokenizer.from_pretrained(args.model,local_files_only=True)
    rows = []
    for task, measures in MEASURES.items():
        records = sources(args.runs,task,cert)
        cfg = read(args.runs/records[2][0]/"config.json")
        path = args.data/task/"131072.jsonl"
        assert sha(path)==cfg["data_sha256"]
        with path.open() as f:
            inputs = list(map(json.loads,f))
        for p,(row,src) in enumerate(zip(read(cert)[task], inputs, strict=True)):
            assert row["pos"]==p
            assert cfg["input_identities"][str(p)] == [src["index"], row["input_sha256"]]
            assert hashlib.sha256(src["input"].encode()).hexdigest() == row["input_sha256"]
            row["task_code"] = int(task == MK)
            raw = np.load(args.runs/f"dev-e5fix-20261211-{task}-snap_gold"/"visibility"/f"{p:03}-original.npy")
            assert raw.shape == (36,32,1920)
            corrected, final = zip(*(masks(layer,row) for layer in raw))
            selections = [raw, np.stack(corrected), np.stack(final)]
            for arm in ("snap_g_random","snap_g_only"):
                selections.append(np.stack([selection(row,arm,l,32,42) for l in range(36)]))
            region, spans = annotation(task,row,src,tokenizer)
            fixed = np.zeros(row["n"],bool)
            fixed[common_mask(row)] = True
            for arm,ids,(rid,traces,scores) in zip(ARMS,selections,records,strict=True):
                digest = hashlib.sha256(ids.astype("<i4",copy=False).tobytes()).hexdigest()
                assert (row["input_sha256"],row["prompt_sha256"],digest)==traces[p], (rid,p,digest,traces[p])
                if arm in ARMS[:3]:
                    assert digest == row[("original_sha256","corrected_gold_sha256","final_sha256")[ARMS.index(arm)]]
                means = np.mean([measure(layer,fixed,region,spans,task) for layer in ids],axis=0)
                rows.append(dict(task=task,pos=p,arm=arm,official_item_score=scores[p],run_id=rid,
                                 selection_sha256=digest,**dict(zip(measures,means,strict=True))))
            if p%10==9:
                print(task,p+1,"items verified",flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (args.output/"items.csv").open("w") as f:
        w=csv.DictWriter(f,fields); w.writeheader()
        for row in rows:
            w.writerow({k:("" if isinstance(v,float) and np.isnan(v) else v) for k,v in row.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("runs","model","data","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    main(parser.parse_args())
