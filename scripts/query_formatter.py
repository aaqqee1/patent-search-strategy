"""Lossless token spacing for the documented Boolean subset. Never edit an input file."""
import argparse
import re
import sys
from pathlib import Path

TOKEN = re.compile(r'"[^"]*"|[():]|[^\s():"]+')
OPS = {"AND", "OR", "NOT"}


def tokenize(source):
    tokens = []
    cursor = 0
    for match in TOKEN.finditer(source):
        if source[cursor:match.start()].strip():
            raise ValueError("unmatched quote")
        word = match.group()
        if any(c in word for c in "“”＂（）：\u200b\ufeff") or any(
                c in word for c in "\n\r\t\v\f\u0085\u2028\u2029"):
            raise ValueError("ambiguous punctuation or control character inside a token")
        if word.startswith('"') and (not word[1:-1].strip() or "\\" in word):
            raise ValueError("empty phrase or unsupported escaping")
        if tokens and match.start() == cursor:
            prev = tokens[-1]
            if (prev == ")" or prev.startswith('"')) and word not in (")", ":"):
                raise ValueError("missing separator after group or phrase")
            if word.startswith('"') and prev not in ("(", ":"):
                raise ValueError("missing separator before phrase")
        tokens.append(word)
        cursor = match.end()
    if source[cursor:].strip() or not tokens:
        raise ValueError("unmatched quote or empty expression")
    return tokens


def format_query(source):
    tokens = tokenize(source)
    pieces = []
    prev = None
    for token in tokens:
        if prev is not None and prev not in ("(", ":") and token not in (")", ":"):
            pieces.append(" ")
        pieces.append(token)
        prev = token
    result = "".join(pieces)
    if tokenize(result) != tokens:
        raise ValueError("formatting changed tokens")
    return result


def read_input(filename):
    if filename == "-":
        return sys.stdin.read()
    return Path(filename).read_text(encoding="utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-", help="one UTF-8 query file or stdin")
    parser.add_argument("--output", help="new UTF-8 file; refuses to overwrite existing files")
    args = parser.parse_args()
    try:
        result = format_query(read_input(args.input))
        if args.output:
            with Path(args.output).open("x", encoding="utf-8") as stream:
                stream.write(result)
        else:
            print(result)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
