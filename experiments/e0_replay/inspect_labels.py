"""Inspect the registered E0 labels on CPU while GPU jobs are queued."""
import argparse
from collections import Counter
import gzip
import itertools
import json
from pathlib import Path
import sys
from preflight import ROOT, NATIVE, sha

sys.path[:0] = [str(ROOT/"src"), str(NATIVE)]
from kv_selection.evidence import prepare_item
from transformers import AutoTokenizer


def inspect(config_path):
    c=json.loads(config_path.read_text())
    assert c["experiment"] in ("E0","E0 smoke") and c["split"]=="RULER_50_development"
    assert Path(c["output"])==config_path.parent
    f=Path(c["data_root"])/c["task"]/"131072.jsonl"
    assert sha(f)==c["data_sha256"] and sha(ROOT/"src/kv_selection/evidence.py")==c["code_files"]["src/kv_selection/evidence.py"]
    tok=AutoTokenizer.from_pretrained(c["tokenizer_root"],local_files_only=True)
    out=Path(c["output"])/"cpu_label_review.jsonl.gz"
    with f.open() as data, gzip.open(out,"xt") as audit:
        for pos,line in enumerate(itertools.islice(data,5)):
            item=prepare_item(json.loads(line),tok,Path(c["qa_root"]),pos in c["item_positions"])
            spans=item.spans
            audit.write(json.dumps(dict(pos=pos,**item.audit,spans=spans))+"\n")
            counts=Counter(s["role"] for s in spans)
            examples={r:next(s["decoded"][:120] for s in spans if s["role"]==r) for r in counts}
            print(c["task"],pos,counts,examples,item.audit["flags"],flush=True)
            if pos in c["item_positions"]:
                print("scoring suffixes",item.audit["suffixes"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--configs",type=Path,nargs="+",required=True)
    for config_path in p.parse_args().configs:
        inspect(config_path)
