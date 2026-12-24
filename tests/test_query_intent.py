"""Exercise the documented JSON interfaces and the Patsnap subset offline."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from query_intent_validator import review
from query_validator import validate
from cpc_rounds import summarize


def example(name):
    text = (ROOT / "references" / (name + ".md")).read_text("utf-8")
    return json.loads(re.search(r"\x60{3}json\n(.*?)\n\x60{3}", text, re.S)[1])


class Scope(unittest.TestCase):
    def test_conflicts(self):
        for expr in ("AUTHORITY:US AND AUTHORITY:CA",
                     "PATENT_TYPE:D AND PATENT_TYPE:B",
                     "SIMPLE_LEGAL_STATUS:1 AND SIMPLE_LEGAL_STATUS:0",
                     "AUTHORITY:US NOT AUTHORITY:US",
                     "AUTHORITY:US AND (TAC:pool OR AUTHORITY:CA)",
                     "(AUTHORITY:CA AND AUTHORITY:US) OR TAC:pool"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                validate(expr)

    def test_all_requested(self):
        with self.assertRaisesRegex(ValueError, "missing PATENT_TYPE"):
            validate("PATENT_TYPE:B", types=["A", "B"])
        with self.assertRaisesRegex(ValueError, "missing AUTHORITY"):
            validate("AUTHORITY:CA", authority=["CA", "US"])
        validate("PATENT_TYPE:B", types=["A", "B"], allow_subset=True)
        with self.assertRaises(ValueError):
            validate("PATENT_TYPE:D", types=["A", "B"], allow_subset=True)

    def test_alternatives(self):
        validate("(AUTHORITY:US AND PATENT_TYPE:B) OR (AUTHORITY:CA AND PATENT_TYPE:A)",
                 ["US", "CA"], ["A", "B"])
        validate("AUTHORITY:US NOT (AUTHORITY:US AND TAC:noise)", ["US"])
        validate("TAC:pool NOT (AUTHORITY:US AND AUTHORITY:CA)")
        validate("CPC:E04H4/144 AND CPC:E06C1/00")

    def test_no_hidden_type_loss(self):
        with self.assertRaises(ValueError):
            validate("PATENT_TYPE:(A OR B) NOT PATENT_TYPE:A", types=["A", "B"])


class Intent(unittest.TestCase):
    def setUp(self):
        self.plan = example("feature-coverage")
        self.a, self.b = self.plan["queries"]

    def test_cli_examples(self):
        for script, name, key in [("query_intent_validator", "feature-coverage", "coverage"),
                                  ("cpc_rounds", "classification", "new_unknown")]:
            p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / (script+".py"))],
                               input=json.dumps(example(name)), text=True, capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(key, json.loads(p.stdout))

    def test_separate(self):
        result = review(self.plan)
        self.assertEqual(result["status"], "STATIC OK")
        self.assertEqual(result["coverage"]["Q1"], {"F1": "all", "F2": "none"})

    def test_merged_modes(self):
        self.plan["queries"] = [self.a]
        self.a["query"] = self.a["query"].replace("pivot*", "(pivot* OR latch*)")
        self.a["targets"] = [["F1"], ["F2"]]
        self.assertEqual(review(self.plan)["status"], "STATIC OK")
        self.a["targets"] = [["F1", "F2"]]
        self.assertEqual(review(self.plan)["status"], "REVIEW")
        self.a["query"] = self.a["query"].replace(" OR latch*", " AND latch*")
        self.assertEqual(review(self.plan)["status"], "STATIC OK")

    def test_false_union(self):
        self.plan["queries"] = [self.a]
        self.a["query"] = self.a["query"].replace("pivot*", "(pivot* AND latch*)")
        self.a["targets"] = [["F1"], ["F2"]]
        self.assertIn("no independent path", review(self.plan)["issues"][0])

    def test_positive_bypass(self):
        for term in ["bracket*", "CPC:E04H4/144", "TACD:platform*"]:
            with self.subTest(term=term):
                self.a["query"] = ("AUTHORITY:US AND PATENT_TYPE:(A OR B) AND "
                                   "(TAC:(ladder* AND pivot*) OR " +
                                   (term if ":" in term else "TAC:" + term) + ")")
                self.assertIn("bypasses", review(self.plan)["issues"][0])

    def test_negated_and_quoted(self):
        self.a["query"] = 'AUTHORITY:US AND PATENT_TYPE:(A OR B) AND TAC:("outer section" NOT pivot*)'
        self.assertEqual(review(self.plan)["status"], "REVIEW")
        self.a["query"] = self.a["query"].replace("NOT pivot*", 'AND "swung up"')
        self.assertEqual(review(self.plan)["status"], "STATIC OK")

    def test_field_specific(self):
        self.plan["features"]["F1"][1] = ["CPC:E04H4/144"]
        self.a["query"] = self.a["query"].replace(" $W10 pivot*", "") + " AND CPC:E04H4/144"
        self.assertEqual(review(self.plan)["status"], "STATIC OK")
        self.a["query"] = self.a["query"].replace("CPC:", "TAC:")
        self.assertEqual(review(self.plan)["status"], "REVIEW")

    def test_unassigned(self):
        self.plan["queries"].pop()
        self.assertIn("F2", review(self.plan)["issues"][0])

    def test_duplicate(self):
        self.plan["queries"].append(dict(self.a, id="Q3"))
        self.assertIn("duplicate", review(self.plan)["issues"][0])

    def test_invalid(self):
        for entry in [dict(self.a, targets=[["F9"]]), dict(self.a, active="false"),
                      dict(self.a, types=["A"]), dict(self.a, active=True)]:
            self.plan["queries"][0] = entry
            with self.assertRaises(ValueError):
                review(self.plan)


class CPC(unittest.TestCase):
    def setUp(self):
        self.data = example("classification")

    def test_dedup_and_delta(self):
        self.data["first"].extend([
            dict(id="US-1000001-A", relevant=True, additional=["E04H 4/144", "E04H4/14"]),
            dict(id="US1000003A", relevant=False, main=["E04H4/14"]),
            dict(id="US1000004A", relevant=None, main=["E04H4/144"])])
        self.data["second"].extend([
            dict(id="US 1,000,001 A", relevant=True, via=["E04H4/144"]),
            dict(id="US1000001B2", relevant=True, via=["E04H4/144"]),
            dict(id="US1000001B2", relevant=True, via=["E04H4/14"]),
            dict(id="US1000003A", relevant=False, via=["E04H4/14"])])
        r = summarize(self.data)
        self.assertEqual(r["first_count"], 3)
        self.assertEqual(r["first_unknown"], 1)
        self.assertEqual(r["candidates"]["E04H4/144"], dict(main=1, additional=0, unranked=0, publications=1))
        self.assertEqual(r["candidates"]["E04H4/14"]["additional"], 1)
        self.assertEqual(r["new_relevant"], {"US1000001B2": ["E04H4/14", "E04H4/144"]})
        self.assertEqual(r["new_unknown"], ["US1000002A"])
        self.assertEqual(r["overlap"], ["US1000001A", "US1000003A"])

    def test_unknown_role(self):
        self.data["first"][0]["unranked"] = ["E04H4/144", "E04H4/14"]
        r = summarize(self.data)["candidates"]
        self.assertEqual(r["E04H4/14"]["unranked"], 1)
        self.assertEqual(r["E04H4/144"]["publications"], 1)

    def test_first_only(self):
        r = summarize(dict(first=[dict(id="US1000001A", relevant=True)]))
        self.assertNotIn("second_count", r)
        self.assertEqual(r["without_cpc"], ["US1000001A"])

    def test_reject_unusable(self):
        for patch in (dict(comparable=False), dict(first=[]),
                      dict(second=[dict(id="US1000001A", relevant=False, via=["E04H4/144"])]),
                      dict(first=[dict(id="US1000001")]),
                      dict(first=[dict(id="US1000001A", main=["E04H*"])])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                summarize(dict(self.data, **patch))


if __name__ == "__main__":
    unittest.main(verbosity=2)
