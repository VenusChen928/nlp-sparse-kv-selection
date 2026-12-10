"""Map complete target sentences to the historical true-prompt token coordinates."""
import argparse
from bisect import bisect_left, bisect_right
import csv
import gzip
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"src/native"),str(ROOT/"experiments/e0_replay")]
from preflight import sha
from kv_selection.evidence import ids_hash, NEEDLE, QUESTION_KEY, MODE
from RULER.pred_pipeline.inference import build_ruler_prompt

def fit(run, output):
    from transformers import AutoTokenizer
    cfg=json.loads((run/"config.json").read_bytes())
    meta,=[r for r in json.loads((ROOT/"results/matched_development/provenance.json").read_bytes())["runs"] if r["run_id"]==run.name]
    assert cfg["split"]=="RULER_50_development" and cfg["arms"]==["snap_gold"] and sha(run/"config.json")==meta["config_sha256"]
    data=Path(cfg["data_root"])/cfg["task"]/"131072.jsonl"
    assert sha(data)==cfg["data_sha256"]==meta["data_sha256"]
    with gzip.open(run/"decoded_labels.jsonl.gz","rt") as f:
        labels={r["pos"]:r for r in map(json.loads,f)}
    tok=AutoTokenizer.from_pretrained(cfg["model_root"],local_files_only=True)
    result=[]
    with data.open() as f:
        for pos,r in enumerate(map(json.loads,f)):
            audit=labels[pos]
            key,=QUESTION_KEY.findall(r["input"].rsplit("\n",1)[-1])
            match,=[m for m in NEEDLE.finditer(r["input"]) if m[1]==key]
            assert r["outputs"]==[match[2]]
            prompt,_=build_ruler_prompt(tok,r,MODE)
            offset=prompt.index(r["input"])
            encoded=tok(prompt,add_special_tokens=False,return_offsets_mapping=True)
            assert ids_hash(encoded.input_ids)==audit["generation_prompt_sha256"]
            starts,ends=zip(*encoded.offset_mapping)
            rec=dict(task=cfg["task"],length=cfg["length"],subset_position=pos,source_index=r["index"],
                     input_sha256=audit["input_sha256"],prompt_sha256=audit["generation_prompt_sha256"])
            for index,name in enumerate(("sentence","key","value")):
                lo,hi=match.span(index)
                a,b=bisect_right(ends,offset+lo),bisect_left(starts,offset+hi)
                assert match[index] in tok.decode(encoded.input_ids[a:b],clean_up_tokenization_spaces=False)
                rec[name+"_start"],rec[name+"_end"]=a,b
            assert (rec["value_start"],rec["value_end"])==(audit["targets"][0]["start"],audit["targets"][0]["end"])
            assert rec["sentence_start"]<=rec["key_start"]<rec["key_end"]<=rec["value_start"]<rec["value_end"]<=rec["sentence_end"]<=audit["scoring_branch_start"]
            rec["sentence_tokens"]=rec["sentence_end"]-rec["sentence_start"]
            assert 0<rec["sentence_tokens"]<=cfg["snap_voted"]==1888
            result.append(rec)
    assert len(result)==50
    with output.open("x") as f:
        writer=csv.DictWriter(f,fieldnames=result[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    print("All 50 complete sentences fit:",min(r["sentence_tokens"] for r in result),max(r["sentence_tokens"] for r in result))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gold-run",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    fit(a.gold_run,a.output)
