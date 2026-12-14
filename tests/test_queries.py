"""Offline regression tests. Run with python -B tests/test_queries.py."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from query_formatter import format_query, tokenize
from query_validator import validate


class TestFormat(unittest.TestCase):
    def test_user_case(self):
        cases = (ROOT / "tests/regression-cases.md").read_text(encoding="utf-8")
        original, expected = re.findall(r"\x60{3}text\n(.*?)\n\x60{3}", cases.split("### T13 ")[1], re.S)[:2]
        self.assertEqual(format_query(original), expected)
        self.assertEqual(tokenize(original), tokenize(expected))
        self.assertEqual(format_query(expected), expected)
        validate(expected, ["US"])

    def test_whitespace(self):
        original = '  TAC : ( "a   b (OR)"\t OR\n柜门*  ) \r\n'
        result = format_query(original)
        self.assertEqual(result, 'TAC:("a   b (OR)" OR 柜门*)')
        validate(result)

    def test_bad_phrases(self):
        for text in ('TAC:"a', 'TAC:"one\nline"', 'TAC:"x\ty"', 'TAC:“a”',
                     'TAC:""', 'TAC:"one""two"', 'TAC:"a"AND TTL:b', '  ', 'TAC:（词）'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                format_query(text)

    def test_cli_preserves_original(self):
        with tempfile.TemporaryDirectory() as temp:
            raw, result = Path(temp) / "source.txt", Path(temp) / "copy.txt"
            data = 'TAC: (柜门  OR\n cabinet*)'.encode()
            raw.write_bytes(data)
            args = [sys.executable, "-B", str(SCRIPTS / "query_formatter.py"), str(raw), "--output"]
            self.assertEqual(subprocess.run(args + [str(result)], capture_output=True).returncode, 0)
            self.assertEqual(result.read_text(encoding="utf-8"), "TAC:(柜门 OR cabinet*)")
            self.assertNotEqual(subprocess.run(args + [str(raw)], capture_output=True).returncode, 0)
            self.assertEqual(raw.read_bytes(), data)
            check = [sys.executable, "-B", str(SCRIPTS / "query_validator.py"), str(result)]
            self.assertEqual(subprocess.run(check, capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run(check + ["--authority", "US"], capture_output=True).returncode, 0)


class TestCheck(unittest.TestCase):
    def test_scope(self):
        validate('AUTHORITY:US AND TAC:chair', authority="US")
        for text in ('AUTHORITY:US AND (TAC:a OR TAC:b)',
                     '(AUTHORITY:(US) AND TAC:a) OR (TAC:b AND AUTHORITY:US)',
                     '(AUTHORITY:US AND TAC:a) NOT TAC:b'):
            validate(text, ["US"])

    def test_scope_leak(self):
        for text in ('(AUTHORITY:US AND TAC:a) OR TAC:b',
                     'TAC:a NOT AUTHORITY:US', 'AUTHORITY:(US OR CA) AND TAC:a',
                     'TAC:"AUTHORITY:US"', 'AUTHORITY:CA AND TTL:a',
                     '(TAC:x AND AUTHORITY:US) OR (TAC:y NOT AUTHORITY:US)'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate(text, ["US"])

    def test_filter_types(self):
        validate('AUTHORITY:CA AND PATENT_TYPE:(A OR B) AND TAC:chair*', ["CA"], ["A","B"])
        validate('PATENT_TYPE:D AND (TTL:"cabinet door" OR LOC:06-04)', types=["D"])
        validate('SIMPLE_LEGAL_STATUS:1 AND UPC:D6/123', active=True)
        with self.assertRaises(ValueError):
            validate('PATENT_TYPE:(A OR D) AND TAC:a', types=["A","B"])
        with self.assertRaises(ValueError):
            validate('(TAC:x AND SIMPLE_LEGAL_STATUS:1) OR TTL:y', active=True)

    def test_proximity(self):
        validate('TACD:((pin $W10 slot) OR (stud $WS opening))')
        validate('TAC:(("support arm" $w4 spring*) AND counterbalanc*)')
        for query in ('TAC:(a $W0 b)', 'TAC:(a $W3)', 'IPC:(B60Q $W4 B60P)'):
            with self.subTest(query=query), self.assertRaises(ValueError):
                validate(query)

    def test_classification(self):
        validate('CPC:E06B9/115 OR IPC:A47B OR LOC:06-04')
        for query in ('CPC:F16B*', 'IPC:(F16B OR A47C*)', 'LOC:06-*', 'CPC:A47B*',
                      'UPC:D6/*', 'IPC:Z99Z'):
            with self.subTest(query=query), self.assertRaises(ValueError):
                validate(query)

    def test_review(self):
        for text in ('TAC:()', 'TAC:(a OR )', 'TAC:(', 'TAC:a)', 'TAC:a AND',
                     'TAC:a OR OR TAC:b', 'TAC:AND', 'TAC:(a b)', 'TAC:(x OR Q1)',
                     'TAC:a  AND TTL:b', 'TAC:a\n', 'TAC:(a AND b OR c)',
                     'TAC:(TAC:foo)', 'UNKNOWN:bar', 'TAC:...', 'AUTHORITY:USA',
                     'TAC:foo AND (TTL:bar OR )', 'TAC:a\nOR TTL:b'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate(text)

    def test_reference_links(self):
        for path in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            text = path.read_text(encoding="utf-8")
            for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if not link.startswith(("https://", "http://")):
                    self.assertTrue((path.parent / link).is_file(), f"{path.name}: {link}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
