"""Run the development-only E5 logging repeat and nested whole-sentence restoration."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"src/native"),str(ROOT/"experiments/e0_replay")]
from kv_selection.evidence import prepare_item
from kv_selection.replay import Replay, exchange
from preflight import register, sha
from qualification import check_budget, official_scores
from RULER.pred_pipeline.inference import set_seed

TASK="niah_multikey_3"
PARENT="dev-matched-20261209a-niah_multikey_3-snap_gold"
FIT=ROOT/"results/gold_evidence/multikey3-sentence-fit.csv"


def nested(base,gold,start,end,cut):
    """Top-k slots start at highest score. Surviving non-gold slots retain their rank."""
    output=gold.copy()
    extra=np.zeros(gold.shape[:-1],dtype=np.uint16)
    restored=np.zeros_like(extra)
    sentence=np.arange(start,end)
    for h,head in enumerate(output):
        inside=(head>=start)&(head<end)
        missing=np.setdiff1d(sentence,head[inside],assume_unique=True)
        old_sentence=base[h][(base[h]>=start)&(base[h]<end)]
        restored[h]=len(np.intersect1d(missing,old_sentence))
        if not len(missing):
            continue
        slots=np.flatnonzero((head<cut)&~inside)[::-1][:len(missing)]
        assert len(slots)==len(missing) and np.array_equal(head[slots],base[h,slots])
        head[slots]=missing
        assert len(np.unique(head))==len(head) and np.isin(sentence,head).all()
        extra[h]=len(slots)
    return output,extra,restored


class NeedleReplay(Replay):
    def __init__(self,model,item,arm,cfg,bounds):
        super().__init__(model,item,arm,cfg)
        self.bounds=bounds
        self.historical_positions={}
        self.extra={}
        self.restored={}

    def transform_selection(self, choices, layer):
        if self.arm == "snap_gold":
            return exchange(choices, self.item, self.arm, self.cfg["seed"]+layer, historical=True)
        return super().transform_selection(choices, layer)

    def prefill(self,module,original,hidden_states,position_embeddings,**kwargs):
        out=super().prefill(module,original,hidden_states,position_embeddings,**kwargs)
        if self.arm=="snap_gold_needle":
            layer=module.layer_idx
            base=self.selected[layer]
            old=exchange(base,self.item,"snap_gold",self.cfg["seed"]+layer,historical=True)
            gold=old[0].cpu().numpy()
            self.historical_positions[layer]=gold.astype("<i4")
            final,extra,restored=nested(base[0].cpu().numpy(),gold,*self.bounds["sentence"],self.item.cut)
            self.extra[layer]=extra
            self.restored[layer]=restored
            self.selected[layer]=torch.as_tensor(final,device=base.device).unsqueeze(0)
        return out

    def observe(self,compute):
        # Snap keeps identical historical position tensors at every emitted token.
        assert self.position_sets.keys() == self.selected.keys()
        assert all(p is self.selected[i] for i,p in self.position_sets.items())
        return super().observe(compute)

    def save_visibility(self,path,record,prior):
        layers=sorted(self.position_sets)
        ids=np.stack([self.position_sets[i][0].cpu().numpy() for i in layers]).astype("<i4")
        assert ids.shape==(36,32,1920)
        digest=hashlib.sha256(ids.tobytes()).hexdigest()
        assert digest==record["steps"][0]["selection_sha256"]
        steps=len(record["tokens"])
        arrays=dict(layer_index=np.array(layers),step_index=np.arange(steps))
        counts={}
        for name,(a,b) in self.bounds.items():
            counts[name]=np.count_nonzero((ids>=a)&(ids<b),axis=-1).astype(np.uint16)
            arrays[name+"_span"]=np.array([a,b])
        counts["key_and_value"]=counts["key"]+counts["value"]
        for name,count in counts.items():
            arrays[name+"_visible_tokens"]=np.broadcast_to(count,(steps,*count.shape))
        assert np.all(counts["value"]==np.diff(self.bounds["value"])[0])
        if self.arm=="snap_gold":
            historical_sha=digest
            arrays["first_original_position_ids"]=ids
        else:
            assert np.all(counts["sentence"]==np.diff(self.bounds["sentence"])[0])
            arrays["extra_evictions"]=np.stack([self.extra[i] for i in layers])
            arrays["inherited_sentence_evictions_restored"]=np.stack([self.restored[i] for i in layers])
            historical_sha=hashlib.sha256(np.stack([self.historical_positions[i] for i in layers]).tobytes()).hexdigest()
        arrays["historical_gold_selection_sha256"]=historical_sha
        np.savez_compressed(path,**arrays)
        return dict(prior_gold_selection_equal=historical_sha==prior["steps"][0]["selection_sha256"],
                    prior_gold_tokens_equal=record["tokens"]==prior["tokens"] if self.arm=="snap_gold" else None,
                    key_full=float((counts["key"]==np.diff(self.bounds["key"])[0]).mean()),
                    joint_key_value_full=float(((counts["key"]==np.diff(self.bounds["key"])[0])&
                                              (counts["value"]==np.diff(self.bounds["value"])[0])).mean()),
                    sentence_full=float((counts["sentence"]==np.diff(self.bounds["sentence"])[0]).mean()))


def run(c):
    from setup_run import validate
    validate(c)
    out=Path(c["output"])
    arm,=c["arms"]
    with FIT.open() as f:
        fitted=list(csv.DictReader(f))
    with (Path(c["data_root"])/TASK/"131072.jsonl").open() as f:
        source=dict(enumerate(map(json.loads,f)))
    with (ROOT/"artifacts"/PARENT/"items.jsonl").open() as f:
        prior={r["pos"]:r for r in map(json.loads,f)}
    assert len(prior)==len(fitted)==len(source)==50 and torch.cuda.is_available() and "H100" in torch.cuda.get_device_name()
    set_seed(c["seed"])
    tok=AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    model=AutoModelForCausalLM.from_pretrained(c["model_root"],torch_dtype=torch.bfloat16,
        device_map={"":"cuda:0"},attn_implementation="sdpa",local_files_only=True).eval()
    assert model.config.model_type=="qwen3" and next(model.parameters()).dtype==torch.bfloat16
    (out/"visibility").mkdir()
    records={}
    audits=[]
    with (out/"items.jsonl").open("x") as f:
        for p,row in source.items():
            fit=fitted[p]
            item=prepare_item(row,tok,Path(c["qa_root"]),False)
            assert int(fit["subset_position"])==p and fit["input_sha256"]==item.audit["input_sha256"] and not item.audit["flags"]
            assert fit["prompt_sha256"]==item.audit["generation_prompt_sha256"]==prior[p]["prompt_sha256"]
            assert c["input_identities"][str(p)]==[row["index"],item.audit["input_sha256"]]
            bounds={n:(int(fit[n+"_start"]),int(fit[n+"_end"])) for n in ("key","value","sentence")}
            replay=NeedleReplay(model,item,arm,c,bounds)
            rec,_=replay.run(tok,c["cap"])
            rec.update(pos=p,index=row["index"],task=TASK,input_sha256=fit["input_sha256"],prompt_tokens=len(item.ids))
            check_budget(c,len(item.ids),rec)
            audit=replay.save_visibility(out/"visibility"/f"{p:02}.npz",rec,prior[p])
            del replay
            audits.append(dict(subset_position=p,**audit))
            records[p,arm]=rec
            f.write(json.dumps(rec)+"\n")
            f.flush()
            print("finished", p, arm, flush=True)
    official_scores(c,source,records)
    (out/"needle_audit.json").write_text(json.dumps(audits,indent=2)+"\n")
    with (out/"retained.sha256").open("x") as f:
        for path in sorted(out.rglob("*")):
            if path.is_file() and path.name!="retained.sha256":
                print(sha(path),path.relative_to(out),file=f)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("config",type=Path)
    a=p.parse_args()
    c=json.loads(a.config.read_bytes())
    job=f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    try:
        register(c,"running",job)
        run(c)
    except BaseException as exc:
        (Path(c["output"])/"failure.json").write_text(json.dumps(dict(reason=str(exc)))+"\n")
        register(c,"failed",job)
        raise
    register(c,"official_scored",job)
