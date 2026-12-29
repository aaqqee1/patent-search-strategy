"""V2.5.1 regression tests for pasted IDs, product titles and wildcard collisions."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from cpc_rounds import summarize
from precision_guard import generic, grounded
from query_intent_validator import review
from review_queue import review as queue
from search_audit import audit, doc
from text_replay import review as replay


def product(terms, query, route="product", **options):
    policy = dict(mode="standard", products=terms, goals={"F":dict(source="test", specific=[])})
    policy.update(options)
    row = dict(id="Q", route=route, tier="core", targets=[["F"]], query=query)
    if route == "design":
        row["types"] = ["D"]
    return dict(policy=policy, features={"F":[terms]}, queries=[row])


class TechnicalTerms(unittest.TestCase):
    def test_truncation_warning_not_synonym(self):
        self.assertFalse(generic("port*"))
        self.assertTrue(generic("part*"))
        self.assertTrue(generic("engag*"))
        self.assertFalse(generic("partition*"))
        p = product(["hub"],"TTL:hub AND TAC:port*")
        result = review(p, strict=True)
        self.assertEqual(result["status"], "STATIC OK")
        self.assertIn("portion", " ".join(result["warnings"]))
        self.assertEqual(p["queries"][0]["query"], "TTL:hub AND TAC:port*")
        for text in ["TAC:(port OR ports)", "TAC:partition*", "(TAC:cable NOT TAC:port*)"]:
            self.assertFalse(review(product(["hub"], "TTL:hub AND "+text))["warnings"])

    def test_text_replay_keeps_literal_wildcard_behavior(self):
        result = replay({"documents":[dict(id="US00000001B2", title="outer portion"),
                                      dict(id="US00000002B2", title="ports")],
                         "queries":[dict(id="a",query="TTL:port*"),
                                    dict(id="b",query="TTL:(port OR ports)",reason="limit prefix")]})
        self.assertEqual(len(result["runs"]["a"]["matched"]), 2)
        self.assertEqual(result["runs"]["b"]["matched"], ["US00000002B2"])

    def test_prefix_alone_cannot_identify_mechanism(self):
        p = product([], "CLMS:(port* $W5 plate*)", "mechanism")
        p["features"]["F"] = [["port*"], ["plate*"]]
        p["queries"][0].update(anchors=[[["port*"],["plate*"]]], tier="supplement")
        p["policy"]["goals"]["F"]["specific"] = [1]
        self.assertEqual(review(p)["status"], "REVIEW")
        p["queries"][0]["query"] = "CLMS:(port* $W5 bayonet*)"
        p["features"]["F"][1] = ["bayonet*"]
        p["queries"][0]["anchors"] = [p["features"]["F"]]
        p["policy"]["goals"]["F"]["specific"] = [1,2]
        self.assertEqual(review(p)["status"], "STATIC OK")

    def test_ambiguous_title_and_alternatives(self):
        for word in ["case","CASES","stand","stand*","stands","pod","pods*"]:
            plan = product([word],"TTL:"+word)
            self.assertEqual(review(plan)["status"], "REVIEW", word)
        plan = product(["tablet stand","stand"], 'TTL:("tablet stand" OR stand)')
        result = review(plan)
        self.assertEqual(result["status"], "REVIEW")
        self.assertEqual(result["weakest"]["Q"][0]["terms"], ["TTL:stand"])
        for word in ["tablet stand","tablet case","charging pod","shed","standard"]:
            self.assertEqual(review(product([word], 'TTL:"'+word+'"'))["status"], "STATIC OK")

    def test_context_must_be_on_same_path(self):
        p = product(["stand"],"TTL:stand AND TAC:(tablet* AND hinge*)",
                    contexts=[[["tablet*"],["hinge*"]]])
        self.assertEqual(review(p)["status"], "STATIC OK")
        for text in ["TTL:stand AND TAC:(tablet* OR hinge*)","TTL:stand NOT TAC:(tablet* AND hinge*)"]:
            p["queries"][0]["query"] = text
            self.assertEqual(review(p)["status"], "REVIEW")
        self.assertEqual(review(product(["holder"], "TTL:holder", ambiguous=["holder"]))["status"],"REVIEW")

    def test_component_design_and_legacy(self):
        p = product(["router"], "TTL:case AND TAC:router")
        self.assertFalse(review(p)["issues"])
        d = product(["case"],"PATENT_TYPE:D AND TTL:case","design")
        for plan in [d, {k:v for k,v in d.items() if k != "policy"}]:
            result = review(plan)
            self.assertEqual(result["status"], "STATIC OK")
            self.assertTrue(result["warnings"])


class PublicationFormat(unittest.TestCase):
    printed = "US 2024/0123456 A1"
    compact = "US20240123456A1"
    corrected = "US20240123456A9"

    def test_normalization(self):
        for kind in ("A1","A2","A9","P1","P4","P9"):
            self.assertEqual(doc("us 2024 / 0123456 "+kind.lower()),"US20240123456"+kind)
        self.assertEqual(doc("US 2024-0123456 A1"), self.compact)
        self.assertEqual(doc("US 12,345,678 B2"),"US12345678B2")

    def test_never_concatenate_or_guess(self):
        for x in ("US 17/123,456","US17/123456A1","US2024/0123456","US2024/0123456B2",
                  "US2024/012345A1","US2024//0123456A1","US2024/0123456A1/US123B2",
                  "US2024/0000000A1","WO2024/0123456A1","US2024/0123456A7","D06/01"):
            with self.assertRaises(ValueError, msg=x):
                doc(x)

    def test_replay_and_audit(self):
        data = dict(documents=[dict(id=self.printed,title="stand")],
                    queries=[dict(id="Q",query="TTL:stand")])
        self.assertEqual(replay(data)["runs"]["Q"]["matched"], [self.compact])
        data["documents"].append(dict(id=self.compact,title="case"))
        with self.assertRaises(ValueError):
            replay(data)
        example = (ROOT/"references/search-audit.md").read_text(encoding="utf8")
        data = json.loads(example.split("\x60\x60\x60json")[1].split("\x60\x60\x60")[0])
        data["controls"][0]["id"] = self.printed
        data["runs"][0]["ids"] = [self.compact]
        q = audit(data)["runs"][data["runs"][0]["id"]]
        self.assertEqual(q["controls"]["positive"]["found"], [self.compact])

    def test_net_and_conflicting_labels(self):
        sample = dict(platform="offline", snapshot="x", scope="US", filters="none",
                      target="tablet holder", comparable=True, unit="publication",
                      labels={self.printed:"relevant"}, runs=[
                          dict(id="A",bucket="core",complete=True,hits=1,ids=[self.printed]),
                          dict(id="B",bucket="supplement",complete=True,hits=2,
                               ids=[self.compact,self.corrected])])
        result = queue(sample)
        self.assertEqual(result["layers"]["supplement"]["queue"], [self.corrected])
        self.assertEqual(result["sources"][self.compact],["A","B"])
        sample["labels"][self.compact] = "wrong_mechanism"
        with self.assertRaises(ValueError):
            queue(sample)

    def test_classification_paths(self):
        code = "E04B1/34321"
        x = summarize(dict(first=[dict(id=self.printed, relevant=True, main=[code])],
                           second=[dict(id=self.compact, relevant=True, via=[code])],comparable=True))
        self.assertEqual(x["overlap"], [self.compact])
        self.assertIn(code, x["candidates"])
        seed = dict(publication=self.printed, relevant=True, pin="synthetic", definition="test")
        self.assertTrue(grounded(seed))
        self.assertFalse(grounded(dict(seed,publication="US17/123456A1")))
