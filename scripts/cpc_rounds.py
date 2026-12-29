"""Summarize CPCs and compare two supplied publication sets. No database access."""
import argparse
from collections import defaultdict
import json
import re
import sys
from query_formatter import read_input
from search_audit import normalize_us_slash


def check(ok, message):
    if not ok:
        raise ValueError(message)


def normalize(value):
    check(isinstance(value, str), "expected string")
    return re.sub(r"\s+", "", value.upper())


def codes(values):
    check(isinstance(values, list), "expected list of CPC symbols")
    result = {normalize(x) for x in values}
    check(all(re.fullmatch(r"[A-HY]\d{2}[A-Z]\d+/\d+", x) for x in result),
          "expected full CPC groups, check official definitions separately")
    return result


def summarize(data):
    check(isinstance(data, dict) and set(data) <= {"first", "second", "comparable"},
          "expected first, optional second and comparable")
    first = data.get("first")
    check(isinstance(first, list) and first, "no first-round export")
    labels, groups = {}, defaultdict(lambda: [set(), set(), set()])

    def record(row, fields):
        check(isinstance(row, dict) and set(row) <= fields, "unsupported row")
        key = normalize(normalize_us_slash(row.get("id"))).replace("-", "").replace(",", "")
        check(re.fullmatch(r"[A-Z]{2}[A-Z]*\d+[A-Z]\d*", key),
              "expected publication number including authority and kind: " + key)
        label = row.get("relevant")
        check(label is None or type(label) is bool, "expected true, false or null")
        check(key not in labels or labels[key] is None or label is None or labels[key] == label,
              "conflicting relevance labels for " + key)
        if key not in labels or label is not None:
            labels[key] = label
        return key

    for row in first:
        key = record(row, {"id", "relevant", "main", "additional", "unranked"})
        for i, role in enumerate(("main", "additional", "unranked")):
            groups[key][i].update(codes(row.get(role, [])))
    base = set(labels)
    relevant = {k for k in base if labels[k] is True}
    stats = defaultdict(lambda: dict(main=0, additional=0, unranked=0, publications=0))
    missing = []
    for key in sorted(relevant):
        main, extra, unknown = groups[key]
        if not (main or extra or unknown):
            missing.append(key)
        for code in main | extra | unknown:
            role = "main" if code in main else "additional" if code in extra else "unranked"
            stats[code][role] += 1
            stats[code]["publications"] += 1
    result = {"unit": "provided publications only", "first_count": len(base),
              "first_relevant": len(relevant), "first_unknown": sum(labels[k] is None for k in base),
              "without_cpc": missing, "candidates": dict(sorted(
                  stats.items(), key=lambda item: (-item[1]["publications"], item[0])))}
    if "second" not in data:
        return result
    check(data.get("comparable") is True, "confirm comparable scope and counting unit")
    check(isinstance(data["second"], list), "expected second-round export")
    sources = defaultdict(set)
    for row in data["second"]:
        key = record(row, {"id", "relevant", "via"})
        via = codes(row.get("via"))
        check(via, "missing second-round search CPC")
        sources[key].update(via)
    new = sources.keys() - base
    result["second_count"] = len(sources)
    result["overlap"] = sorted(base & sources.keys())
    result["new_relevant"] = {k: sorted(sources[k]) for k in sorted(new) if labels[k] is True}
    result["new_unknown"] = sorted(k for k in new if labels[k] is None)
    result["new_irrelevant"] = sorted(k for k in new if labels[k] is False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-")
    try:
        report = summarize(json.loads(read_input(parser.parse_args().input)))
    except (ValueError, OSError, RecursionError) as exc:
        print("REVIEW:", exc, file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
