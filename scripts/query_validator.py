"""Conservative static checker for explicitly fielded Patsnap Boolean queries."""
import argparse
import re
import sys
from query_formatter import OPS, format_query, read_input, tokenize

FIELDS = {"TAC", "TACD", "TTL", "CPC", "IPC", "LOC", "UPC", "AUTHORITY",
          "PATENT_TYPE", "SIMPLE_LEGAL_STATUS"}
CHECKS = {"AUTHORITY": r"[A-Z]{2}", "PATENT_TYPE": r"[ABUD]",
          "SIMPLE_LEGAL_STATUS": r"\d+", "LOC": r"\d{2}(-\d{2})?",
          "CPC": r"[A-HY](?:\d{2}(?:[A-Z](?:\d+(?:/\d+)?)?)?)?",
          "IPC": r"[A-H](?:\d{2}(?:[A-Z](?:\d+(?:/\d+)?)?)?)?"}


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self):
        value = self.peek()
        if value is None:
            raise ValueError("missing operand or closing parenthesis")
        self.i += 1
        return value

    def atom(self, field):
        word = self.take()
        if word == "(":
            tree = self.expression(field)
            if self.take() != ")":
                raise ValueError("expected ')' or explicit Boolean operator")
            return tree
        if word in {":", ")"} or word.upper() in OPS:
            raise ValueError("expected operand at token %s" % self.i)
        if self.peek() == ":":
            if field or word not in FIELDS:
                raise ValueError("nested or unsupported field: " + word)
            self.take()
            return self.atom(word)
        if not field:
            raise ValueError("use an explicit supported field: " + word)
        if field in {"CPC", "IPC", "LOC", "UPC"} and any(c in word for c in "*?＄$"):
            raise ValueError("classification wildcard: " + word)
        if field in CHECKS and not re.fullmatch(CHECKS[field], word):
            raise ValueError("unsupported value for " + field + ": " + word)
        if not word.startswith('"') and (word in {"...", "…"} or
                re.fullmatch(r"Q\d+", word, re.I) or
                re.search(r"[{}\[\]<>;$,=|\\]", word) or
                not any(c.isalnum() for c in word)):
            raise ValueError("placeholder or unsupported token: " + word)
        return ("term", field, word)

    def expression(self, field=None):
        tree = self.atom(field)
        op = None
        while self.peek() in OPS or re.fullmatch(r"\$[Ww](?:[1-9]\d*|[Ss])", self.peek() or ""):
            current = self.take()
            if current.startswith("$") and field not in {"TTL", "TAC", "TACD"}:
                raise ValueError("only use proximity inside a text field")
            if op and current != op:
                raise ValueError("group mixed operators explicitly with parentheses")
            op = current
            tree = (op, tree, self.atom(field))
        return tree

    def parse(self):
        tree = self.expression()
        if self.peek() is not None:
            raise ValueError("unexpected token or missing operator: " + self.peek())
        return tree


def guarded(tree, key, allowed):
    """Sufficient positive guard on every OR path. NOT right side cannot supply one."""
    op, a, b = tree
    if op == "term":
        return a == key and b in allowed
    if op == "AND" or op.startswith("$"):
        return guarded(a, key, allowed) or guarded(b, key, allowed)
    if op == "OR":
        return guarded(a, key, allowed) and guarded(b, key, allowed)
    return guarded(a, key, allowed)


def validate(source, authority=None, types=None, active=False):
    if source != format_query(source):
        raise ValueError("non-canonical whitespace; format a copy first")
    tree = Parser(tokenize(source)).parse()
    for key, allowed in (("AUTHORITY", authority), ("PATENT_TYPE", types),
                         ("SIMPLE_LEGAL_STATUS", ["1"] if active else None)):
        if isinstance(allowed, str):
            allowed = [allowed]
        if allowed and not guarded(tree, key, set(allowed)):
            raise ValueError("cannot confirm " + key + " guard on every positive branch")
    return tree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-")
    parser.add_argument("--authority", action="append", help="allowed code, repeat as needed")
    parser.add_argument("--type", dest="types", action="append", choices=list("ABUD"))
    parser.add_argument("--active", action="store_true")
    args = parser.parse_args()
    try:
        # A single transport newline at EOF is not part of the query.
        validate(read_input(args.input).removesuffix("\n"), args.authority, args.types, args.active)
    except (OSError, ValueError, RecursionError) as error:
        print("REVIEW: " + str(error), file=sys.stderr)
        return 1
    print("STATIC OK (supported subset only; no platform submission)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
