import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from query_intent_validator import review


class Precision(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="Q", targets=[["F"]],
                        near=[dict(feature="F", pair=[1, 2], field="TAC", limit=15)])
        self.plan = dict(features={"F":[["rail*", "bar*"], ["pivot*", "swing*"]]},
                         queries=[self.row])

    def check(self, expr, ok):
        self.row["query"] = expr
        result = review(self.plan)
        self.assertEqual(result["status"], "STATIC OK" if ok else "REVIEW", result)

    def test_pairs(self):
        self.check("TAC:((rail* OR bar*) $W15 (pivot* OR swing*))", True)
        self.check("TAC:(pivot* $W7 rail*)", True)
        for op in ("AND", "$W99", "$WS"):
            self.check(f"TAC:(rail* {op} pivot*)", False)
        self.check("TACD:(rail* $W7 pivot*)", False)
        self.row["near"][0]["limit"] = "WS"
        self.check("TAC:(rail* $WS pivot*)", True)
        self.check("TAC:(rail* $W7 pivot*)", False)

    def test_no_false_credit(self):
        for expr in ["TAC:((rail* $W5 pivot*) OR (bar* AND swing*))",
                     "TAC:((rail* AND pivot*) NOT (rail* $W5 pivot*))",
                     "TAC:((rail* $W5 other) AND pivot*)",
                     "TAC:((rail* AND pivot*) $W8 other)"]:
            self.check(expr, False)

    def test_anchor_alternatives(self):
        self.row["anchors"] = [[["TTL:ladder"]], [["rail*"], ["swing*"]]]
        self.check("TAC:(rail* $W5 pivot*) AND AN:ladder", False)
        self.check("TAC:(rail* $W5 swing*)", True)
        self.check("TAC:(rail* $W5 pivot*) AND TTL:ladder", True)
        self.check("TAC:(rail* $W5 pivot*) AND (TTL:ladder OR IN:smith)", False)

    def test_per_feature(self):
        self.plan["features"]["G"] = [["trap"]]
        self.row["targets"].append(["G"])
        self.check("TAC:((rail* $W5 pivot*) OR trap)", True)
        self.check("TAC:((rail* AND pivot*) OR trap)", False)

    def test_invalid_rule(self):
        self.row["near"][0]["pair"] = [0, 1]
        with self.assertRaises(ValueError):
            self.check("TAC:(pivot* $W7 rail*)", False)
