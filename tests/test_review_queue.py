import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from review_queue import review


class ReviewQueue(unittest.TestCase):
    def setUp(self):
        example = (ROOT / "references/review-queue.md").read_text(encoding="utf-8")
        self.data = json.loads(example.split("```json")[1].split("```")[0])
        self.core, self.supp, self.deep = self.data["runs"]
        self.last = self.deep["ids"][-1]

    def test_queue_keeps_versions_and_all_sources(self):
        self.data["runs"].append(dict(self.supp, id="B2"))
        self.data["runs"].reverse()
        result = review(self.data)
        layer = result["layers"]["supplement"]
        self.assertEqual(layer["queue"], self.supp["ids"][2:0:-1])
        self.assertEqual(result["layers"]["description"]["queue"], [self.last])
        self.assertCountEqual(result["sources"]["US00000001B2"], ["A", "B", "B2"])
        self.assertEqual(result["unique_observed"], 4)
        self.assertTrue(result["alerts"])
        self.assertEqual(layer["net"]["observed"], 2)
        self.assertTrue(layer["net"]["exact"])

    def test_four_metrics(self):
        result = review(self.data)
        layers = result["layers"]
        self.assertEqual(layers["core"]["cumulative"]["positives"]["rate"], 0.5)
        self.assertEqual(layers["description"]["cumulative"]["positives"]["rate"], 1)
        self.assertEqual(layers["supplement"]["quality"]["wrong_mechanism"]["rate"], 0.5)
        self.assertEqual(result["branches"]["B"]["quality"]["cross_industry"]["rate"], 1/3)
        self.assertEqual(layers["description"]["quality"]["new_relevant"], [self.last])

    def test_partial_baseline_and_missing_labels(self):
        self.core.update(complete=False, hits=None)
        self.data["labels"] = {self.last: "relevant"}
        result = review(self.data)["layers"]
        self.assertEqual(result["core"]["cumulative"]["unknown_positive"], [self.last])
        self.assertFalse(result["description"]["net"]["exact"])
        self.assertIsNone(result["supplement"]["quality"]["wrong_mechanism"]["rate"])
        self.assertEqual(result["supplement"]["quality"]["cross_industry"]["unknown"], 2)
        self.assertIsNone(result["description"]["quality"]["new_relevant"])
        self.assertEqual(result["description"]["quality"]["provisional_new_relevant"], [self.last])

    def test_reject_incomparable_or_ambiguous_data(self):
        for patch in [dict(comparable=False), dict(unit="family"), dict(budget=True),
                      dict(positives=["US123"]), dict(labels={self.last: "cross_industry"})]:
            with self.assertRaises(ValueError):
                review(dict(self.data, **patch))
        for patch in [dict(comparable=False), dict(platform="other"), dict(hits=2), dict(snapshot="later"),
                      dict(status="failed"), dict(target="different"), dict(id="C"),
                      dict(complete=False, ids=["US1B2", "us-1-b2"])]:
            with self.assertRaises(ValueError):
                review(dict(self.data, runs=[self.core, dict(self.supp, **patch), self.deep]))

    def test_one_empty_core_no_fake_layers(self):
        self.data["runs"] = [dict(self.core, hits=0, ids=[])]
        self.data.pop("positives")
        result = review(self.data)
        self.assertEqual(list(result["layers"]), ["core"])
        self.assertIsNone(result["layers"]["core"]["cumulative"]["positives"]["rate"])
        self.assertEqual(result["alerts"], [])
