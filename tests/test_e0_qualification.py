import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/matched_replay"))
from qualification import inspect_pair


class QualificationTest(unittest.TestCase):
    def compare(self, gap, max_difference, changed=True, id_pair=("A", "A")):
        reference = dict(tokens=[10], pred="a", steps=[{"selection_sha256":id_pair[0]}])
        item = dict(index=501, tokens=[20 if changed else 10], pred="b" if changed else "a",
                    steps=[{"selection_sha256":id_pair[1]}],
                    deltas=[dict(step=0, ref_margin=gap, max=max_difference,
                                 mean=0.26, same_argmax=not changed)])
        return inspect_pair(9, "quest_gather", item, reference, {"max_logit_warning":1, "mean_logit_warning":0.25})

    def test_inclusive_reference_margin(self):
        tie = self.compare(0.25, 0.5)
        self.assertTrue(tie["numerical_tie_flip"])
        self.assertFalse(tie["hard_failures"])
        equality = self.compare(0.5, 0.5)
        self.assertTrue(equality["numerical_tie_flip"])
        self.assertFalse(equality["hard_failures"])
        self.assertTrue(self.compare(0.75, 0.5)["hard_failures"])

    def test_warning_and_selection_do_not_cancel_each_other(self):
        same = self.compare(3.0, 1.1, changed=False)
        self.assertEqual(len(same["warnings"]), 1)
        self.assertFalse(same["hard_failures"])
        wrong_ids = self.compare(0.25, 0.5, id_pair=("A", "B"))
        self.assertTrue(wrong_ids["hard_failures"])

    def test_final_verdict(self):
        import json
        import tempfile
        from unittest.mock import patch
        from qualification import finish, REFERENCES
        arms = list(REFERENCES) + list(REFERENCES.values())
        with tempfile.TemporaryDirectory() as root:
            cfg = dict(task="niah_multikey_3", output=root, item_positions=[0], arms=arms,
                       prompt_limit=1920,budget=2048,formal_tolerances={"max_logit_warning":1,"mean_logit_warning":.25})
            recs = {}
            for arm in arms:
                quest = arm.startswith("quest")
                step = {"dense_count":2048} if arm in ("dense_reference","all_visible") else dict(
                    sparse_layers=34 if quest else 36, prompt_per_layer_head=1920, generated_per_layer_head=0,
                    total_per_layer_head=1920, underfill=0, dense_per_layer_head=2048 if quest else 0,
                    selection_sha256="equal")
                recs[0,arm] = dict(index=101,arm=arm,prompt_tokens=2048,tokens=[11],pred="a",steps=[step],
                                   seconds=1,allocated_gib=1,reserved_gib=1,cap_hit=False,
                                   deltas=[dict(step=0,max=1.5,mean=.3,ref_margin=.25,same_argmax=True)])
            scores = {key:100 for key in recs}
            scores[0,"snap_physical"] = 0
            backend = recs[0,"snap_physical"]
            backend.update(tokens=[12],pred="b")
            backend["deltas"][0]["same_argmax"]=False
            with patch("qualification.official_scores",return_value=scores):
                finish(cfg,{},recs)
                result=json.loads((Path(root)/"qualification.json").read_text())
                self.assertTrue(result["passed"])
                self.assertEqual((result["tie_flips"],result["warnings"]),(1,3))
                backend["deltas"][0]["ref_margin"]=1.75
                with self.assertRaisesRegex(ValueError,"qualification halted"):
                    finish(cfg,{},recs)
                self.assertFalse(json.loads((Path(root)/"qualification.json").read_text())["passed"])
                backend["deltas"][0]["ref_margin"]=.25
                backend["steps"][0]["selection_sha256"]="wrong"
                with self.assertRaisesRegex(ValueError,"qualification halted"):
                    finish(cfg,{},recs)
                backend["steps"][0]["total_per_layer_head"]=2049
                with self.assertRaisesRegex(ValueError,"budget accounting violation"):
                    finish(cfg,{},recs)
