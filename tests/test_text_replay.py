import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from text_replay import review


class Replay(unittest.TestCase):
    def setUp(self):
        example = (ROOT / "references/text-replay.md").read_text(encoding="utf-8")
        self.data = json.loads(example.split("```json")[1].split("```")[0])

    def test_paired_diff(self):
        runs = review(self.data)["runs"]
        a, b, c = [x["id"] for x in self.data["documents"]]
        self.assertEqual(runs["base"]["matched"], [a, b])
        self.assertEqual(runs["base"]["unknown"], [c])
        self.assertEqual(runs["narrow"]["diff"]["removed_negative"], [b])
        self.assertEqual(runs["short"]["diff"]["lost_positive"], [a])
        self.assertEqual(runs["short"]["diff"]["uncertain"], [c])

    def one(self, query, **data):
        return review(dict(documents=[dict(id="US1000001A1", **data)],
                           queries=[dict(id="x", query=query)]))["runs"]["x"]

    def test_boundaries(self):
        for query in ('TAC:(rail $W10 post)', 'TAC:"rail post"'):
            self.assertTrue(self.one(query, title="rail", abstract="post", claims=[])["missed"])
            self.assertTrue(self.one(query, title="", abstract="", claims=["rail", "post"])["missed"])
        self.assertTrue(self.one("TAC:(rail AND post)", title="rail", claims="post")["matched"])
        self.assertTrue(self.one('CLMS:(rail $W1 "sliding joint")',
                                 claims="Sliding-joint rail")["matched"])
        self.assertTrue(self.one('TTL:(rail $W2 rail)', title="rail")["missed"])

    def test_unknown_exclusion(self):
        expr = "TTL:rail NOT CPC:E04B"
        self.assertTrue(self.one(expr, title="rail")["unknown"])
        self.assertTrue(self.one(expr, title="other")["missed"])
        self.assertTrue(self.one(expr, title="rail", cpc=["E04B"])["missed"])
        self.assertTrue(self.one("IPC:E04B OR TTL:rail", title="rail")["matched"])
        self.assertTrue(self.one("AUTHORITY:US AND TTL:rail", title="rail")["unknown"])
        self.assertTrue(self.one("PATENT_TYPE:B AND CLMS:rail", patent_type="D")["missed"])

    def test_unsupported_or_malformed(self):
        for expr in ("AN:Alice", "TAC:r*l", "TAC:*rail", "TAC:(x $W3 y $W3 z)", "TTL:"):
            with self.assertRaises(ValueError):
                self.one(expr, title="rail")
        with self.assertRaises(ValueError):
            self.one("TTL:rail", title=1)
        self.data["queries"][1]["variable"] = "distance"
        with self.assertRaises(ValueError):
            review(self.data)
        self.data["queries"].pop(1)
        self.data["documents"].append(self.data["documents"][0])
        with self.assertRaises(ValueError):
            review(self.data)
