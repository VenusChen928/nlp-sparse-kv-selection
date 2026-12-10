"""Check complete oracle-document restoration against actual QA replay token positions."""
import argparse
import csv
import gzip
import json
import sys
from pathlib import Path

from transformers import AutoTokenizer

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"src/native"),str(ROOT/"experiments/e0_replay")]
from kv_selection.evidence import prepare_item
from preflight import sha


def check(anchor, output):
    c=json.loads((anchor/"config.json").read_bytes())
    assert (c["task"],c["arms"],c["array_index"],c["length"])==("qa_1",["snap_correct"],16,131072)
    data=Path(c["data_root"])/"qa_1/131072.jsonl"
    assert sha(data)==c["data_sha256"]
    tok=AutoTokenizer.from_pretrained(c["model_root"],local_files_only=True)
    with gzip.open(anchor/"decoded_labels.jsonl.gz","rt") as f:
        labels={r["pos"]:r for r in map(json.loads,f)}
    rows=[]
    with data.open() as f:
        for pos,row in enumerate(map(json.loads,f)):
            item=prepare_item(row,tok,Path(c["qa_root"]),False)
            assert not item.audit["flags"] and item.audit["generation_prompt_sha256"]==labels[pos]["generation_prompt_sha256"]
            assert c["input_identities"][str(pos)]==[row["index"],item.audit["input_sha256"]]
            spans=[s for s in item.spans if s["role"]=="target"]
            assert spans
            gold={i for s in spans for i in range(s["start"],s["end"])}
            tail=len(item.ids)-c["snap_protected"]
            eligible=sum(i<item.cut for i in gold)
            protected=sum(i>=tail for i in gold)
            gap=len(gold)-eligible-protected
            full=eligible<=c["snap_voted"] and gap==0
            rows.append(dict(task=c["task"],length=c["length"],subset_position=pos,source_index=row["index"],
                             input_sha256=item.audit["input_sha256"],gold_tokens=len(gold),protected_gold=protected,
                             eligible_gold=eligible,gap_gold=gap,available_slots=c["snap_voted"],
                             restoration="full" if full else "partial"))
    assert len(rows)==50
    with output.open("x") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    partial=sum(r["restoration"]=="partial" for r in rows)
    print(f"{len(rows)-partial} fit, {partial} partial. Gold tokens {min(r['gold_tokens'] for r in rows)} through {max(r['gold_tokens'] for r in rows)}.")
    if partial>10:
        raise ValueError("More than ten QA documents cannot be completely restored")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--anchor",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    check(args.anchor,args.output)
