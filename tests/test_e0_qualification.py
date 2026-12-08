import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/e0_replay"))
from qualification import inspect_pair


class QualificationTest(unittest.TestCase):
    def compare(self, gap, max_difference, changed=True, id_pair=("A", "A")):
        reference = dict(tokens=[10], pred="a", steps=[{"selection_sha256":id_pair[0]}])
        item = dict(index=501, tokens=[20 if changed else 10], pred="b" if changed else "a",
                    steps=[{"selection_sha256":id_pair[1]}],
                    deltas=[dict(step=0, ref_margin=gap, max=max_difference,
                                 mean=0.26, same_argmax=not changed)])
        return inspect_pair(9, "quest_gather", item, reference, {"max_logit_warning":1, "mean_logit_warning":0.25})

    def test_strict_reference_margin(self):
        tie = self.compare(0.25, 0.5)
        self.assertTrue(tie["numerical_tie_flip"])
        self.assertFalse(tie["hard_failures"])
        self.assertTrue(self.compare(0.5, 0.5)["hard_failures"])
        self.assertTrue(self.compare(0.75, 0.5)["hard_failures"])

    def test_warning_and_selection_do_not_cancel_each_other(self):
        same = self.compare(3.0, 1.1, changed=False)
        self.assertEqual(len(same["warnings"]), 1)
        self.assertFalse(same["hard_failures"])
        wrong_ids = self.compare(0.25, 0.5, id_pair=("A", "B"))
        self.assertTrue(wrong_ids["hard_failures"])
