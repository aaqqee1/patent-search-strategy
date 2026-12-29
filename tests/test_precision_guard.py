"""Regression tests for branch admission and the documented command line."""
import json
import re
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from query_intent_validator import review
from precision_guard import generic


class GuardTest(unittest.TestCase):
    def setUp(self):
        example = (ROOT / "references/precision-check.md").read_text("utf8")
        self.plan = json.loads(re.search(r"\x60{3}json\n(.*?)\n\x60{3}", example, re.S)[1])
        self.row = self.plan["queries"][0]
        self.policy = self.plan["policy"]

    def check(self, issue=None):
        result = review(self.plan, strict=True)
        self.assertEqual(result["profile"], "2.5")
        if issue:
            self.assertEqual(result["status"], "REVIEW", result)
            self.assertIn(issue, " ".join(result["issues"]))
        else:
            self.assertEqual(result["status"], "STATIC OK", result)
        return result

    def test_cli(self):
        def run():
            return subprocess.run([sys.executable, "-B", "-X", "utf8",
                                   str(ROOT / "scripts/query_intent_validator.py"), "--strict", "-"],
                                  text=True, capture_output=True, encoding="utf8",
                                  input=json.dumps(self.plan))
        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "STATIC OK")
        del self.plan["policy"]
        self.assertEqual(review(self.plan)["profile"], "legacy")
        failure = run()
        self.assertEqual(failure.returncode, 1)
        self.assertIn("policy required", failure.stderr)

    def test_generic_weakest(self):
        for term in ("connect*", "engag*", "slot*", "groove*", "channel*", "receiv*",
                     "attach*", "mount*", "protrusion*", "connectors", "mounting", "grooves"):
            self.assertTrue(generic(term), term)
        self.assertFalse(generic("opposing grooves"))
        plan = dict(features={"F":[["shed"],["post*"],["H-shaped","H section","H profile","slot*"]]},
                    queries=[dict(id="T4", targets=[["F"]],
                                  query='TAC:(shed AND post* AND ("H-shaped" OR "H section" OR "H profile" OR slot*))')])
        r = review(plan)
        self.assertIn("generic term", " ".join(r["issues"]))
        self.assertEqual(len(r["weakest"]["T4"]), 3)
        self.assertEqual(set(r["weakest"]["T4"][0]["terms"]), {"TAC:shed", "TAC:post*", "TAC:slot*"})

    def test_context_per_path(self):
        self.plan["features"]["F1"] = [["shed", "modular enclosure"]]
        self.policy["goals"]["F1"]["specific"] = []
        self.row.clear()
        self.row.update(id="P", tier="core", route="product", targets=[["F1"]])
        for q in ("TAC:shed AND (TAC:roof* OR TAC:wall*)", 'TTL:"modular enclosure"',
                  "TAC:shed NOT TAC:(roof* AND wall*)", 'TTL:shed OR TAC:shed'):
            self.row["query"] = q
            self.check("ambiguous product")
        for q in ("TTL:shed", "TAC:(shed AND (roof* OR gable*) AND wall*)"):
            self.row["query"] = q
            self.check()

    def test_tight_pair_must_involve_distinguishing_term(self):
        self.row["near"] = []
        self.row["query"] = self.row["query"].replace("$W6", "$W20")
        self.check("tight physical pair")
        self.row["query"] = self.row["query"].replace("$W20", "$W4")
        self.check()
        self.row["query"] += " AND TTL:shed"
        self.check("still requires product")

    def test_generic_bypass_and_anchors(self):
        self.plan["features"]["F1"][0].append("slot*")
        self.row["query"] = self.row["query"].replace('"H section"', '"H section" OR slot*')
        self.check("generic term")
        self.row["anchors"] = [[["slot*"]]]
        self.check("anchor can be satisfied")

    def test_plain_pair_only(self):
        self.plan["features"]["F1"] = [["panel*"],["slot*"]]
        self.row.update(query="CLMS:(panel* $W3 slot*)", near=[], anchors=[[["panel*"]]])
        del self.row["authority"], self.row["types"]
        self.check("distinguishing physical term")

    def test_physical_claim_phrases_without_shape_or_distance(self):
        groups = [["opposing grooves"], ["panel edges"]]
        self.plan["features"]["F1"] = groups
        self.row.update(query='CLMS:("opposing grooves" AND "panel edges")', near=[], anchors=[groups])
        del self.row["authority"], self.row["types"]
        self.check()
        self.row["query"] = self.row["query"].replace("CLMS:", "TAC:")
        self.check("tight physical pair")

    def test_classification_needs_both_source_and_structure(self):
        self.row.update(route="classification")
        self.check("lacks classification")
        self.row["query"] += " AND CPC:E04B1/34321"
        self.check("need verified seed")
        self.policy["classes"] = {"CPC:E04B1/34321":dict(publication="US00000001B2", relevant=True,
                                                         pin="synthetic", definition="test only")}
        self.check()
        self.row["query"] = self.row["query"].replace('CLMS:', '(CPC:E04B1/34321 OR (CLMS:') + "))"
        self.check("missing physical")

    def test_description_is_a_separate_layer(self):
        self.row["query"] = self.row["query"].replace("CLMS:", "TACD:")
        for req in self.row["near"]:
            req["field"] = "TACD"
        self.check("separate TACD")
        self.row["tier"] = "description"
        self.check()

    def test_shared_product_gate(self):
        free = deepcopy(self.row)
        self.row.update(id="A", route="local", tier="core", query=self.row["query"] + " AND TTL:shed")
        self.plan["features"]["F2"] = [["cam*"],["lever*"]]
        self.policy["goals"]["F2"] = dict(source="example", specific=[1])
        self.plan["queries"].append(dict(id="C", route="local", tier="core", targets=[["F2"]],
                                         anchors=[[["cam*"],["lever*"]]],
                                         query="TTL:shed AND TAC:(cam* $W5 lever*)"))
        self.check("shared product gate")
        self.policy["mode"] = "focused"
        self.check()
        self.policy["mode"] = "screen"
        self.plan["queries"].append(free)
        self.check()
