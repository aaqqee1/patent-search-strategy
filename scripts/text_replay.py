"""English fielded sample replay. Offline approximation only, never platform results."""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import re
import sys

from query_validator import CHECKS, SCOPES, validate
from search_audit import doc, need, text

FIELDS = {"TTL": ("title",), "CLMS": ("claims",),
          "TAC": ("title", "abstract", "claims"),
          "TACD": ("title", "abstract", "claims", "description")}
META = {*SCOPES, "CPC", "IPC", "LOC", "UPC"}
LABELS = ("positive", "negative", "boundary", "unknown")


def words(s):
    return re.findall("[a-z0-9]+", s.lower())


def pattern(raw):
    value = raw.strip('"')
    prefix = value.endswith("*")
    literal = value[:-1] if prefix else value
    parts = words(literal)
    need(parts and re.fullmatch(r"[a-zA-Z0-9 ._/-]+", literal) and
         (not prefix or len(parts) == 1 and not raw.startswith('"')),
         "replay expects English terms, phrases or simple trailing *: " + raw)
    return parts, prefix


def alternative_terms(node):
    op, left, right = node
    if op == "term":
        return left, [right]
    need(op == "OR", "replay proximity operands require terms or OR groups")
    a, x = alternative_terms(left)
    b, y = alternative_terms(right)
    need(a == b, "mixed proximity fields")
    return a, x + y


def near(left, right, n):
    # End-to-start distance: adjacent words are one apart, overlap does not count.
    for earlier, later in ((left, right), (right, left)):
        starts = sorted(lo for lo, _ in later)
        for _, end in earlier:
            j = bisect_left(starts, end + 1)
            if j < len(starts) and starts[j] <= end + n:
                return True
    return False


class Document:
    def __init__(self, row):
        self.sections, self.codes, self.cache = {}, {}, {}
        for k in FIELDS["TACD"]:
            values = row.get(k)
            if values is None:
                continue
            if isinstance(values, str):
                values = [values]
            need(isinstance(values, list) and all(isinstance(x, str) for x in values),
                 "bad text segments for " + k)
            for j, value in enumerate(values):
                self.sections[k, j] = words(value)
        self.missing = {k for k in FIELDS["TACD"] if row.get(k) is None}
        for k in META:
            v = row.get(k.lower())
            if v is None:
                continue
            if isinstance(v, str):
                v = [v]
            need(isinstance(v, list) and (k not in SCOPES or len(v) == 1) and
                 all(isinstance(x, str) and re.fullmatch(CHECKS.get(k, r"\S+"), x) for x in v),
                 "bad metadata for " + k)
            self.codes[k] = set(v)

    def spans(self, section, term):
        key = section, term
        if key not in self.cache:
            parts, prefix = pattern(term)
            tokens = self.sections[section]
            n = len(parts)
            self.cache[key] = [
                (i, i+n-1) for i, word in enumerate(tokens)
                if (word.startswith(parts[0]) if prefix else
                    word == parts[0] and (n == 1 or tokens[i:i+n] == parts))]
        return self.cache[key]

    def match(self, node):
        op, a, b = node
        if op in {"AND", "OR", "NOT"}:
            x, y = self.match(a), self.match(b)
            if op == "NOT" and y is not None:
                y = not y
            decisive = op == "OR"
            if decisive in (x, y):
                return decisive
            return None if None in (x, y) else not decisive
        if op == "term":
            if a in META:
                return None if a not in self.codes else b in self.codes[a]
            need(a in FIELDS, "unsupported replay field: " + a)
            field, left, right = a, [b], []
        else:
            field, left = alternative_terms(a)
            other, right = alternative_terms(b)
            need(field in FIELDS and field == other, "unsupported proximity field")
            n = 99 if op.upper() == "$WS" else int(op[2:])
        for term in left + right:
            pattern(term)  # reject unsupported input even with missing text
        for section in self.sections:
            if section[0] not in FIELDS[field]:
                continue
            ls = [s for t in left for s in self.spans(section, t)]
            if ls and (not right or near(ls, [s for t in right for s in self.spans(section, t)], n)):
                return True
        return None if self.missing.intersection(FIELDS[field]) else False


def change(a, b):
    """Identify a pure word-distance or field substitution, not causal effects."""
    if a == b:
        return "same"
    if a[0] == b[0] == "term":
        return "field" if a[1] in FIELDS and b[1] in FIELDS and a[2] == b[2] else "other"
    if a[0] != b[0]:
        return "distance" if (a[0].startswith("$") and b[0].startswith("$")
                              and a[1:] == b[1:]) else "other"
    changes = {change(a[1], b[1]), change(a[2], b[2])} - {"same"}
    return changes.pop() if len(changes) == 1 else "other"


def review(data):
    groups = {k: set() for k in LABELS}
    docs, runs = {}, {}
    for key in ("documents", "queries"):
        need(isinstance(data.get(key), list) and data[key], "empty " + key)
    for row in data["documents"]:
        key = doc(row["id"])
        label = row.get("label", "unknown")
        need(key not in docs and label in LABELS, "duplicate ID or bad label")
        groups[label].add(key)
        docs[key] = Document(row)
    for i, row in enumerate(data["queries"]):
        text(row, "id", "query")
        name = row["id"]
        need(name not in runs, "duplicate query ID")
        ast = validate(row["query"])
        results = {k: d.match(ast) for k, d in docs.items()}
        hits, absent, unknown = (set(k for k in docs if results[k] is state)
                                 for state in (True, False, None))
        entry = runs[name] = dict(query=row["query"], matched=sorted(hits),
                                  missed=sorted(absent), unknown=sorted(unknown))
        entry["controls"] = {k: dict(found=sorted(group & hits), missing=sorted(group & absent),
                                    unknown=sorted(group & unknown)) for k, group in groups.items()}
        if not i:
            baseline, before, missed, pending = ast, hits, absent, unknown
            continue
        text(row, "reason")
        added, removed = hits & missed, before & absent
        kind = change(baseline, ast)
        need(row.get("variable", kind) == kind, "incorrect change type for " + name)
        entry.update(reason=row["reason"], change=kind,
                     diff=dict(added=sorted(added), removed=sorted(removed),
                               lost_positive=sorted(removed & groups["positive"]),
                               added_positive=sorted(added & groups["positive"]),
                               added_negative=sorted(added & groups["negative"]),
                               removed_negative=sorted(removed & groups["negative"]),
                               uncertain=sorted(pending | unknown)))
    return {"mode": "offline English text approximation only", "baseline": next(iter(runs)),
            "runs": runs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-")
    name = parser.parse_args().input
    try:
        raw = sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
        print(json.dumps(review(json.loads(raw.decode("utf-8-sig"))), ensure_ascii=False, indent=2))
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError, OSError) as error:
        parser.exit(1, "REVIEW: " + str(error) + "\n")
