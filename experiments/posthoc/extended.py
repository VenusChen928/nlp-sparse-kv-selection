"""Run the approved fixed-gold and two-dense-layer development interventions."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from campaign import GEOMETRY, ROOT, SINGLE, SINGLE_PREFIX, sha
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"src/native")]
from kv_selection.posthoc_masks import selection, summarize_prefix
from kv_selection.replay import Replay, exchange
from qualification import official_scores
from run import prepared_items
from RULER.pred_pipeline.inference import set_seed


class ExtendedReplay(Replay):
    def __init__(self, model, item, arm, cfg, row):
        super().__init__(model,item,arm,cfg)
        self.row = row
        self.dense_layers = {0,1} if arm == "snap_dense01" else set()
        self.shadow = {}
        self.qa_audit = arm=="snap_g_random" and cfg["task"]=="qa_1"

    def prefill(self,module,original,hidden_states,position_embeddings,**kwargs):
        i = module.layer_idx
        if self.dense_layers:
            return super().prefill(module,original,hidden_states,position_embeddings,**kwargs)
        if self.qa_audit:
            # Audit the reference selection using this new arm's existing dense prefill.
            # The historical mask is only measured and never used during decoding.
            output = super().prefill(module,original,hidden_states,position_embeddings,**kwargs)
            prior = exchange(self.selected[i],self.item,"snap_gold",self.cfg["seed"]+i,allow_partial=True,historical=True)
            self.shadow[i] = prior[0].cpu().numpy().astype("<i4")
        else:
            output = original(hidden_states=hidden_states,position_embeddings=position_embeddings,**kwargs)
        ids = selection(self.row,self.arm,i,module.config.num_attention_heads,self.cfg["random_seed"])
        self.selected[i] = torch.from_numpy(ids).to(device=hidden_states.device).unsqueeze(0)
        return output

    def decode(self,module,original,hidden_states,position_embeddings,**kwargs):
        if module.layer_idx in self.dense_layers:
            return original(hidden_states=hidden_states,position_embeddings=position_embeddings,**kwargs)
        return super().decode(module,original,hidden_states,position_embeddings,**kwargs)

    def observe(self,compute):
        info=super().observe(compute)
        assert set(self.position_sets)==set(range(36))-self.dense_layers
        assert all(p is self.selected[i] for i,p in self.position_sets.items())
        info.update(dense_layers=len(self.dense_layers),
                    dense_per_layer_head=self.n+self.step if self.dense_layers else 0)
        return info

    def audit(self, record, anchor):
        row=self.row
        width = row["fixed_count"] if self.arm=="snap_g_only" else 1920
        for step,s in enumerate(record["steps"]):
            assert (s["prompt_per_layer_head"],s["generated_per_layer_head"],s["total_per_layer_head"])==(width,step,width+step)
            assert width<=1920 and width+step<=2048 and s["query_heads"]==32
            assert s["sparse_layers"]==36-len(self.dense_layers)
        if self.dense_layers:
            all_ids=np.stack([v[0].cpu().numpy() for _,v in sorted(self.selected.items())]).astype("<i4")
            assert hashlib.sha256(all_ids.tobytes()).hexdigest()==anchor["steps"][0]["selection_sha256"]
            return dict(dense_layer_ids=[0,1],original_snap_selection_equal=True)
        selected=np.stack([v[0].cpu().numpy() for _,v in sorted(self.selected.items())])
        assert selected.shape==(36,32,width) and np.all(np.diff(np.sort(selected,axis=-1),axis=-1)>0)
        is_gold=np.zeros(self.n,dtype=bool)
        for a,b in row["gold_spans"]:
            is_gold[a:b]=True
        counts=is_gold[selected].sum(axis=-1)
        assert (counts==row["gold_count"]).all()
        prefix_hits, complete, sinks=summarize_prefix(selected,row["prefix_end"])
        assert complete==sinks==36*32 and prefix_hits==36*32*row["prefix_end"]
        assert ((selected>=self.n-32).sum(axis=-1)==32).all()
        result=dict(gold_full=1.0,gold_tokens=row["gold_count"],other_prompt_tokens=width-row["gold_count"],
                    nonmandatory_context_tokens=width-row["fixed_count"],prefix_full=1.0)
        if self.qa_audit:
            old=np.stack([ids for _,ids in sorted(self.shadow.items())])
            digest=hashlib.sha256(old.tobytes()).hexdigest()
            hits,full,sink=summarize_prefix(old,row["prefix_end"])
            equal=digest==row["snap_selection_sha256"]
            if equal:
                assert row["prefix_hits_low"]<=hits<=row["prefix_hits_high"]
            result["qa_reference"]=dict(selection_sha256=digest,historical_hash_equal=equal,
                                        prefix_hits=hits,prefix_full_heads=full,sink_heads=sink)
        return result


def run(c):
    assert torch.cuda.is_available() and "H100" in torch.cuda.get_device_name()
    set_seed(c["seed"])
    arm,=c["arms"]
    task=c["task"]
    out=Path(c["output"])
    with (Path(c["data_root"])/task/"131072.jsonl").open() as f:
        source=dict(enumerate(map(json.loads,f)))
    with (ROOT/"artifacts"/c["parent_run_id"]/"items.jsonl").open() as f:
        anchor={r["pos"]:r for r in map(json.loads,f)}
    replay_type = ExtendedReplay
    if c["posthoc_stage"] == "x45":
        from prefix_replay import PrefixReplay
        replay_type = PrefixReplay
    if arm == "snap_dense01":
        geometry = [None] * 50
    elif task == SINGLE:
        geometry = json.loads(SINGLE_PREFIX.read_bytes())
    else:
        geometry = json.loads(GEOMETRY.read_bytes())[task]
    assert len(source)==len(geometry)==len(anchor)==50
    tok=AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    model=AutoModelForCausalLM.from_pretrained(c["model_root"],torch_dtype=torch.bfloat16,
             device_map={"":"cuda:0"},attn_implementation="sdpa",local_files_only=True).eval()
    assert model.config.model_type=="qwen3" and model.config.num_hidden_layers==36 and model.config.num_attention_heads==32
    records={}
    with (out/"items.jsonl").open("x") as f:
        for pos,item in prepared_items(c,source,tok):
            row=geometry[pos]
            assert item.audit["generation_prompt_sha256"]==anchor[pos]["prompt_sha256"]
            if row:
                assert row["pos"]==pos and row["prompt_sha256"]==item.audit["generation_prompt_sha256"] and row["n"]==len(item.ids)
            replay=replay_type(model,item,arm,c,row)
            rec,_=replay.run(tok,c["cap"])
            rec.update(pos=pos,index=item.row["index"],task=task,input_sha256=item.audit["input_sha256"],prompt_tokens=len(item.ids))
            rec["posthoc"]=replay.audit(rec,anchor[pos])
            records[pos,arm]=rec
            f.write(json.dumps(rec)+"\n")
            f.flush()
            del replay
    official_scores(c,source,records)
    with (out/"retained.sha256").open("x") as f:
        for path in sorted(out.rglob("*")):
            if path.is_file() and path.name!="retained.sha256":
                print(sha(path),path.relative_to(out),file=f)
