"""Verified CPU inputs for the final figure and table packet."""
import csv
import gzip
import hashlib
import json
from functools import lru_cache
from pathlib import Path
import subprocess

import numpy as np
from layout import translate

ROOT = Path(__file__).resolve().parents[1]
BASE = "23b1e2bb44ab4588cf93e69a901b67c41266d62b"
DEV = "RULER_50 development"
CONF = "fixed150 confirmation"
REPLAY = "matched replay"
NATIVE = "native"
GOLD = "snap_gold_prefix"
RESTORED = "corrected_gold"
FINAL_PREFIX = "snap_gold_corrected_prefix"
CORRECTION = "gold_evidence/correction/"
MK = "niah_multikey_3"
SINGLE = "niah_single_3"
QA_CERTIFICATES = "results/gold_evidence/final-prefix/mask-certificates.json"


def qa1_filler_ranges():
    rows = json.loads((ROOT/QA_CERTIFICATES).read_bytes())["qa_1"]
    sizes = {"G+Random": [], "Snap+Gold+prefix": [], "extra instruction tokens": []}
    assert [r["pos"] for r in rows] == list(range(50))
    for r in rows:
        (lo, hi), = r["gold_spans"]
        assert r["prefix_end"] <= lo < hi <= r["context_end"] <= r["cut"] <= r["n"]-32
        document = r["context_end"] - r["prefix_end"] - (hi-lo)
        extra = r["cut"] - r["context_end"]
        sizes["G+Random"].append(document)
        sizes["Snap+Gold+prefix"].append(document + extra)
        sizes["extra instruction tokens"].append(extra)
    return {name: (min(values), max(values)) for name, values in sizes.items()}


def qa1_filler_note():
    ranges = {name: f"{low:,}–{high:,}" for name, (low, high) in qa1_filler_ranges().items()}
    return (f"On QA-1, both arms fix the gold document, opening prefix and final 32 tokens, and G+Random "
            f"samples from {ranges['G+Random']} non-gold document positions per item. Snap+Gold+prefix can "
            f"retain positions from a pool of {ranges['Snap+Gold+prefix']}, including {ranges['extra instruction tokens']} "
            "extra tokens of the answer-format instruction before the question, whose text lies outside both pools.")


def csvread(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def dumpcsv(path, rows):
    with Path(path).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def name(task, arm, split):
    if arm == FINAL_PREFIX:
        assert split == DEV and task in (MK, "qa_1")
        return [f"dev-rq3prefix-20261212-{task}-{arm}"]
    if arm == RESTORED:
        assert split == DEV and task in (MK, "qa_1")
        unit = "snap_gold_needle" if task == MK else "snap_gold"
        return [f"dev-e5fix-20261211-{task}-{unit}"]
    if split == CONF:
        return [f"confirm-20261210a-{task}-{arm}-s{i}" for i in range(3)]
    post = (arm in (GOLD, "snap_g_only", "snap_g_random", "snap_correct_prefix", "snap_dense01")
            or (arm == "quest_frozen" and task not in ("qa_1", "niah_multivalue")))
    return [("dev-posthoc-20261211-" if post else "dev-matched-20261209a-") + task + "-" + arm]


class Inputs:
    def __init__(self, runs):
        self.runs = runs
        with (ROOT/"provenance/runs/registry.tsv").open() as f:
            self.registry = {r["run_id"]:r for r in csv.DictReader(f, delimiter="\t")}
        self.files = {}

    def raw(self, rid, filename):
        folder = self.runs/rid
        reg = self.registry[rid]
        assert reg["status"] == "official_scored"
        path = folder/filename
        if path not in self.files:
            manifest = dict(s.split(maxsplit=1)[::-1] for s in (folder/"retained.sha256").read_text().splitlines())
            actual = digest(path)
            assert actual == manifest[filename]
            if filename == "config.json":
                assert actual == reg["config_sha256"]
            self.files[path] = (actual,reg["code_revision"])
        return path

    @lru_cache(maxsize=None)
    def items(self, task, arm, split=DEV):
        result = {}
        for rid in name(task, arm, split):
            cfg = json.loads(self.raw(rid,"config.json").read_bytes())
            scores = {int(r["subset_position"]):r for r in csvread(self.raw(rid,"official/item_scores.csv"))}
            preds = {int(r["ID"].split("/")[-2]):r["Prediction"] for r in csvread(self.raw(rid,"official/submission.csv"))}
            run_arm = rid.split(task + "-")[-1] if arm == RESTORED else arm
            assert cfg["task"] == task and cfg["arms"] == [run_arm] and cfg["length"] == 131072
            with self.raw(rid,"items.jsonl").open() as f:
                for line in f:
                    r = json.loads(line)
                    p = r["pos"]
                    assert p not in result and r["index"] == int(scores[p]["source_index"])
                    assert [r["index"],r["input_sha256"]] == cfg["input_identities"][str(p)]
                    ss = r["steps"]
                    vis = [s["visibility"] for s in ss if "visibility" in s]
                    assert vis or arm=="all_visible"
                    full = [v["full"] for v in vis] or [1.]
                    exposure = [v["distractor_fraction_of_visible_prompt"] for v in vis]
                    if len(full)==1:
                        full = full*len(ss)
                    assert len(full)==len(ss)
                    result[p] = dict(source_index=r["index"], input_sha256=r["input_sha256"], prompt_sha256=r["prompt_sha256"],
                        official_score=float(scores[p]["official_item_score"]), raw=r["pred"], pred=preds[p], full=full,
                        exposure=float(np.mean(exposure)) if exposure else None, sha=ss[0].get("selection_sha256"),
                        audit=r.get("posthoc",{}), rid=rid)
        assert set(result)==set(range(150 if split==CONF else 50))
        return result

    def origin(self,t,a,s=DEV,file="items.jsonl"):
        return "|".join(str(self.raw(r,file).relative_to(ROOT)) for r in name(t,a,s))

    def evidence(self,t,arm,split):
        out={}
        for rid in name(t,arm,split):
            with self.raw(rid,f"official/{t}.jsonl").open() as f:
                for line in f:
                    r=json.loads(line)
                    p=int(r["others"]["id"].split("/")[-2])
                    assert hashlib.sha256(r["input"].encode()).hexdigest()==self.items(t,arm,split)[p]["input_sha256"]
                    out[p]=r
        return out


def audit_exchange(inputs):
    from matched_development import paired
    geo=json.loads((ROOT/"results/posthoc/x2-geometry.json").read_bytes())
    rows=[]
    def record(task,arm,split,n,heads,sinks,full,src,why):
        rows.append(dict(task=task,arm=arm,split=split,n=n,head_observations=heads,position_zero_heads=sinks,
            full_prefix_heads=full,position_zero_pct=100*sinks/heads if isinstance(sinks,int) else None,
            full_prefix_pct=100*full/heads if isinstance(full,int) else None,source=src,availability=why))
    for t in (MK,"qa_1"):
        items=inputs.items(t,GOLD)
        for a,kind in (("snap_correct","snap_correct"),("whole-needle Gold" if t==MK else "document Gold","control")):
            d=[r["audit"] for r in items.values()]
            record(t,a,DEV,50,57600,sum(x[kind+"_sink_heads"] for x in d),sum(x[kind+"_full_heads"] for x in d),
                   inputs.origin(t,GOLD),"Historical selection SHA-256 verified by X4")
    rid="dev-e5needle-20261210a-niah_multikey_3-snap_gold"
    heads=sinks=full=0
    for p,old in inputs.items(MK,"snap_gold").items():
        with np.load(inputs.raw(rid,f"visibility/{p:02}.npz")) as arc:
            ids=arc["first_original_position_ids"]
            assert hashlib.sha256(ids.astype("<i4").tobytes()).hexdigest()==old["sha"]
            assert ids.shape==(36,32,1920)
            hits=(ids<geo[MK][p]["prefix_end"]).sum(axis=-1)
            sinks+=int((ids==0).any(axis=-1).sum())
            full+=int((hits==geo[MK][p]["prefix_end"]).sum())
            heads+=hits.size
    record(MK,"value Gold",DEV,50,heads,sinks,full,f"artifacts/{rid}/visibility/*.npz","Saved original IDs matched all 50 legacy hashes")
    for split,arm in [(DEV,"snap_random"),(CONF,"snap_gold"),(CONF,"snap_random")]:
        data=inputs.items(MK,arm,split)
        for rid in name(MK,arm,split):
            folder=inputs.runs/rid
            cfg=json.loads(inputs.raw(rid,"config.json").read_bytes())
            for current in ("kv_selection/replay.py","baselines/snapkv/common/policy.py"):
                f = translate(current, reverse=True)
                code=subprocess.check_output(["git","-C",str(ROOT),"show",cfg["code_revision"]+":"+f])
                assert hashlib.sha256(code).hexdigest()==cfg["code_files"][f]
                if f.endswith("/replay.py"):
                    assert b"head[slots[:k]]" in code and b"np.flatnonzero((head < item.cut) & ~is_gold)" in code
                else:
                    assert b"votes.topk(k, dim=-1).indices" in code
            assert not list(folder.rglob("*.npz"))
            with inputs.raw(rid,"items.jsonl").open() as f:
                for line in f:
                    r=json.loads(line)
                    assert "selection_sha256" in r["steps"][0] and "posthoc" not in r
                    for step in r["steps"]:
                        keys=set(step) | set(step.get("visibility",{}))
                        assert not any("prefix" in k or "sink" in k or "position_ids" in k for k in keys)
        record(MK,arm,split,len(data),len(data)*1152,None,None,inputs.origin(MK,arm,split),
               "No retained original IDs, vote tensors or prefix counters")
    pairs=[]
    for t in ("qa_1",MK):
        stat=paired(inputs.items(t,GOLD),inputs.items(t,"snap_correct"),True)
        pairs.append(dict(task=t,**stat))
    return rows,pairs


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(exist_ok=True,parents=True)
    rows,pairs=audit_exchange(Inputs(a.runs.resolve()))
    dumpcsv(a.output/"sink.csv",rows)
    dumpcsv(a.output/"x4-original.csv",pairs)
    for r in rows: print(r["task"],r["arm"],r["split"],r["position_zero_pct"],r["full_prefix_pct"])
    print(pairs)
