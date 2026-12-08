import unittest
from kv_selection.visibility import span_visibility


class VisibilityTest(unittest.TestCase):
    def test_fragmented_union_and_per_layer(self):
        result = span_visibility([[[1,2,9],[3,4,8]],[[1,2,3],[1,2,3]]], [(1,4)])
        self.assertEqual(result["full"], .5)
        self.assertEqual(result["mean_token"], .75)
        self.assertEqual(result["union_full"], 1.)
        self.assertEqual(result["per_layer"], [0,1])

    def test_distinct_spans_and_half_open_end(self):
        result = span_visibility([[[3,4,5]]], [(3,5),(5,7)])
        self.assertEqual(result["full"], .5)
        self.assertEqual(result["mean_token"], .75)

    def test_duplicates_do_not_count(self):
        with self.assertRaises(ValueError):
            span_visibility([[[1,1]]], [(1,3)])
