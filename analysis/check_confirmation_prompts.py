"""Compare both prepared splits to the same canonical source rendering on CPU."""
import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from transformers import AutoTokenizer

from seal_confirmation import ROOT, TASKS, KEY, identity, verified_rows
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"src/native")]
from kv_selection.evidence import MODE, ids_hash
from RULER.pred_pipeline.inference import build_ruler_prompt


def check(legacy, fresh, model, output):
    manifest = json.loads((fresh/"manifest.json").read_bytes())
    dev = legacy/"RULER/data/RULER_50"
    dev_cells = {c["dataset"]: c for c in json.loads((dev/"manifest.json").read_bytes())["files"]
                 if c["context_length"] == 131072}
    tok = AutoTokenizer.from_pretrained(model, local_files_only=True)
    report = {}
    for task in TASKS:
        cell = dev_cells[task]
        panel = manifest["panels"][task]
        pool = list(verified_rows(legacy/cell["source_path"], cell["source_sha256"]))
        ref = ROOT/"artifacts"/f"dev-matched-20261209a-{task}-snap_correct"
        with gzip.open(ref/"decoded_labels.jsonl.gz","rt") as f:
            historical = {r["pos"]:r for r in map(json.loads,f)}
        structures = set()
        samples = {}
        for split, root, positions, checksum in (
            ("development", dev, cell["source_positions"], cell["output_sha256"]),
            ("confirmation", fresh, [r["source_position"] for r in panel["rows"]], panel["data_sha256"])):
            lengths, overheads = [], []
            for i,row in enumerate(verified_rows(root/task/"131072.jsonl", checksum)):
                source = pool[positions[i]]
                assert row == {**source,"task":task}
                prompt, meta = build_ruler_prompt(tok,row,MODE)
                raw_prompt, raw_meta = build_ruler_prompt(tok,source,MODE)
                assert prompt == raw_prompt and meta == raw_meta
                assert meta["uses_chat_template"] and meta["uses_answer_prefix"] and prompt.endswith(row["answer_prefix"])
                left, user, right = prompt.partition(row["input"])
                assert user and left and right and right.endswith(row["answer_prefix"])
                key, = KEY.findall(row["input"].rsplit("\n",1)[-1])
                assert row["answer_prefix"].count(key) == 1
                structure = (left, right.removesuffix(row["answer_prefix"]), row["answer_prefix"].replace(key,"<KEY>"))
                if split=="development":
                    structures.add(structure)
                elif structure not in structures:
                    raise ValueError(f"{task} row {i}: fresh template or answer prefix differs")
                ids = tok.encode(prompt,add_special_tokens=False)
                if split=="development":
                    assert (len(ids),ids_hash(ids)) == (historical[i]["actual_prompt_tokens"],historical[i]["generation_prompt_sha256"])
                else:
                    rec = panel["rows"][i]
                    assert (rec["subset_position"],rec["source_index"],rec["input_sha256"],rec["target_instance_sha256"]) == (i,row["index"],*identity(row))
                lengths.append(len(ids))
                overheads.append(len(ids)-row["length"])
            assert len(lengths)==len(positions)
            samples[split] = dict(n=len(lengths), min_q1_median_q3_max=np.percentile(lengths,[0,25,50,75,100]).tolist(),
                                  rendered_minus_declared_range=[min(overheads),max(overheads)])
        report[task] = dict(scaffolds=[list(v) for v in sorted(structures)], **samples)
        print(task, samples, flush=True)
    output.write_text(json.dumps(dict(manifest_sha256=hashlib.sha256((fresh/"manifest.json").read_bytes()).hexdigest(),
                                     tokenizer=str(model), mode=MODE, tasks=report), indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("legacy","fresh","model","output"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    check(a.legacy,a.fresh,a.model,a.output)
