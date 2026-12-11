"""Locate the pre-context prefix on each canonical single-3 development prompt."""
import argparse
from bisect import bisect_left
import hashlib
import json
from pathlib import Path
import sys

from transformers import AutoTokenizer
from campaign import ROOT, SINGLE, sha
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/native")]
from kv_selection.evidence import MODE, ids_hash
from RULER.pred_pipeline.inference import build_ruler_prompt


def locate(runs, data):
    rid = f"dev-matched-20261209a-{SINGLE}-snap_correct"
    record, = [r for r in json.loads((ROOT / "results/matched_development/provenance.json").read_bytes())["runs"]
               if r["run_id"] == rid]
    folder = runs / rid
    assert sha(folder / "config.json") == record["config_sha256"]
    assert sha(folder / "items.jsonl") == record["traces_sha256"]
    config = json.loads((folder / "config.json").read_bytes())
    assert data.resolve() == Path(config["data_root"])
    source = data / SINGLE / "131072.jsonl"
    assert sha(source) == record["data_sha256"]
    tok = AutoTokenizer.from_pretrained(config["tokenizer_root"], local_files_only=True)
    rows = []
    with source.open() as f, (folder / "items.jsonl").open() as traces:
        for p, (line, trace) in enumerate(zip(f, traces, strict=True)):
            src, old = json.loads(line), json.loads(trace)
            prompt, _ = build_ruler_prompt(tok, src, MODE)
            text = src["input"]
            start = prompt.index(text) + text.index("\n") + 1
            encoded = tok(prompt, return_offsets_mapping=True, add_special_tokens=False)
            digest = ids_hash(encoded.input_ids)
            assert p == old["pos"] and src["index"] == old["index"] and digest == old["prompt_sha256"]
            assert hashlib.sha256(text.encode()).hexdigest() == old["input_sha256"]
            end = bisect_left([x[0] for x in encoded.offset_mapping], start)
            assert 0 < end < old["prompt_tokens"]
            rows.append(dict(pos=p, n=len(encoded.input_ids), prefix_end=end, prompt_sha256=digest))
    assert len(rows) == 50
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("runs", "input", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    rows = locate(args.runs, args.input)
    with args.output.open("x") as f:
        json.dump(rows, f, indent=2)
        f.write("\n")
    print("Verified", len(rows), "historic prompts. Prefix widths:", sorted({r["prefix_end"] for r in rows}))
