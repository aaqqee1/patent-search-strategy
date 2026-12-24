import json
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from search_audit import audit


class Samples(unittest.TestCase):
    def setUp(self):
        example = (ROOT / "references/search-audit.md").read_text(encoding="utf-8")
        self.data = json.loads(example.split("```json")[1].split("```")[0])
        self.run = self.data["runs"][0]

    def test_miss_vs_unknown(self):
        later = dict(self.run, id="Q2", ids=["US00000002B2"], complete=False)
        self.data["runs"].append(later)
        q = audit(self.data)["runs"]["Q2"]
        self.assertEqual(q["controls"]["positive"]["known"], 0)
        self.assertEqual(q["controls"]["negative"]["found"], later["ids"])
        self.assertNotIn("lost_positive", q)
        later["complete"] = True
        self.assertEqual(audit(self.data)["runs"]["Q2"]["lost_positive"], self.run["ids"])

    def test_zero_or_unknown(self):
        self.run.update(ids=[], hits=0, retrieved=0, reviewed=0)
        self.assertEqual(audit(self.data)["observed_union"], [])
        for state in ("not-run", "uncertain", "failed"):
            self.run["status"] = state
            with self.assertRaises(ValueError):
                audit(self.data)

    def test_preserve_original(self):
        self.data["original"] = self.run["submitted"] + " "
        with self.assertRaises(ValueError):
            audit(self.data)
        self.run.update(reason="spacing", hits=None)
        with self.assertRaises(ValueError):
            audit(self.data)
        self.run["complete"] = False
        self.assertEqual(len(audit(self.data)["observed_union"]), 1)
