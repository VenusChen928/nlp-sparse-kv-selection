"""Run matched replay and reconcile live masks with the CPU certificate."""
import hashlib
import json
import os
from pathlib import Path
import sys

import torch

from campaign import CERT, ROOT, validate
from masks import masks
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"src/native"), str(ROOT/"experiments/e0_replay")]
from kv_selection.replay import Replay
from preflight import register
from run import run


class FinalPrefix(Replay):
    def __init__(self, model, item, arm, cfg, reference, row):
        super().__init__(model, item, arm, cfg, reference)
        self.row = row
        assert (item.cut, len(item.ids), item.audit["prefix_end"], item.audit["generation_prompt_sha256"]) == (
            row["cut"],row["n"],row["prefix_end"],row["prompt_sha256"])
        self.hashes = [hashlib.sha256() for _ in range(3)]
        self.layers = 0

    def transform_selection(self, choices, layer):
        assert layer == self.layers
        self.layers += 1
        raw = choices[0].cpu().numpy()
        start, final = masks(raw, self.row)
        for ids, h in zip((raw,start,final),self.hashes,strict=True):
            h.update(ids.astype("<i4",copy=False).tobytes())
        return torch.as_tensor(final, device=choices.device).unsqueeze(0)

    def run(self, tokenizer, cap):
        record, trace = super().run(tokenizer, cap)
        assert self.layers == 36 and all(self.position_sets[i] is self.selected[i] for i in range(36))
        keys = ("original_sha256","corrected_gold_sha256","final_sha256")
        for key,h in zip(keys,self.hashes,strict=True):
            assert self.row[key] == h.hexdigest(), key
        assert record["steps"][0]["selection_sha256"] == self.row["final_sha256"]
        record["prefix_match_audit"] = {key:self.row[key] for key in keys}
        record["prefix_match_audit"].update(prefix_complete_heads=1152, gold_complete_heads=1152, width=1920)
        return record, trace


if __name__ == "__main__":
    cfg = json.loads(Path(sys.argv[1]).read_bytes())
    job = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    try:
        validate(cfg)
        register(cfg,"running",job)
        by_hash = {r["input_sha256"]:r for r in json.loads(CERT.read_bytes())[cfg["task"]]}
        def factory(model,item,arm,c,reference):
            return FinalPrefix(model,item,arm,c,reference,by_hash[item.audit["input_sha256"]])
        run(cfg,factory)
    except BaseException as error:
        (Path(cfg["output"])/"failure.json").write_text(json.dumps({"reason":repr(error)})+"\n")
        register(cfg,"failed",job)
        raise
    register(cfg,"official_scored",job)
