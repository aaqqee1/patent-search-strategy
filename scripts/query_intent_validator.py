"""Offline Patsnap feature coverage. Match declared atoms, never infer real-world relevance."""
import argparse
import json
import sys
from query_formatter import read_input
from query_validator import SCOPES, validate
from precision_guard import Guard


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strings(items):
    return isinstance(items, list) and bool(items) and all(
        isinstance(x, str) and x.strip() and x == x.strip() for x in items)


def feature_index(features):
    """A feature is an AND of synonym groups. Share labels to collapse redundant paths."""
    require(isinstance(features, dict) and strings(list(features)), "expected feature IDs")
    groups, index = {}, {}
    for name, sets in features.items():
        require(isinstance(sets, list) and sets and all(strings(s) for s in sets),
                f"{name}: expected nonempty synonym groups")
        groups[name] = set()
        for i, synonyms in enumerate(sets):
            label = name, i
            groups[name].add(label)
            for term in synonyms:
                index.setdefault(term.casefold(), set()).add(label)
    return groups, index


def requirements(row, features, groups, index):
    """Compile optional per-query anchors and feature-specific near pairs."""
    anchors = row.get("anchors", [])
    require(isinstance(anchors, list), "anchors must be a list of alternatives")
    alternatives = []
    for n, sets in enumerate(anchors):
        require(isinstance(sets, list) and sets and all(strings(s) for s in sets),
                "each anchor is a list of synonym groups")
        ids = set()
        for i, synonyms in enumerate(sets):
            label = (None, n, i)
            ids.add(label)
            for term in synonyms:
                index.setdefault(term.casefold(), set()).add(label)
        alternatives.append(ids)
    rules = row.get("near", [])
    require(isinstance(rules, list), "near must be a list")
    pairs = []
    for i, rule in enumerate(rules):
        require(isinstance(rule, dict) and set(rule) == {"feature", "pair", "field", "limit"},
                "near expects feature, pair, field, limit")
        f, pair, field, limit = (rule[k] for k in ("feature", "pair", "field", "limit"))
        require(isinstance(f, str) and f in features and any(f in t for t in row["targets"]),
                "near must reference a target feature")
        require(isinstance(pair, list) and len(pair) == 2 and
                all(type(j) is int and 1 <= j <= len(features[f]) for j in pair)
                and pair[0] != pair[1], "bad group pair (one-based)")
        require(field in ("TAC", "TACD", "CLMS", "TTL") and
                (limit == "WS" or type(limit) is int and limit > 0), "bad field or limit")
        a, b = ((f, j - 1) for j in pair)
        require(not {t.casefold() for t in features[f][pair[0]-1]}.intersection(
            t.casefold() for t in features[f][pair[1]-1]), "overlapping near synonyms")
        token = (f, "near", i)
        groups[f].add(token)
        pairs.append((a, b, field, limit, token))
    return alternatives, pairs


def simple_fields(node):
    op, a, b = node
    if op == "term":
        return {a}
    if op == "OR":
        return simple_fields(a) | simple_fields(b)
    return {None}  # no automatic credit for complex/nested proximity operands


def paths(node, index, pairs=()):
    op, a, b = node
    if op == "term":
        if a in SCOPES:
            return {frozenset()}
        word = b.strip('"').casefold()
        keys = [f"{a}:{word}".casefold()]
        if a in {"TAC", "TACD", "CLMS", "TTL"}:
            keys.append(word)
        return {frozenset().union(*(index.get(k, ()) for k in keys))}
    left = paths(a, index, pairs)
    if op == "NOT":
        return left
    right = paths(b, index, pairs)
    if op == "OR":
        result = left | right
    else:
        require(len(left) * len(right) <= 65536, "too many paths, split this query")
        applicable = []
        if pairs and op.startswith("$"):
            distance = "WS" if op.upper() == "$WS" else int(op[2:])
            fields = simple_fields(a) | simple_fields(b)
            for u, v, field, limit, token in pairs:
                if fields == {field} and (distance == limit or
                        type(distance) is int and type(limit) is int and distance < limit):
                    applicable.append((u, v, token))
        result = set()
        for x in left:
            for y in right:
                marks = {token for u, v, token in applicable
                         if (u in x and v in y) or (v in x and u in y)}
                result.add(x | y | marks)
    require(len(result) <= 4096, "too many paths, split this query")
    return result


def review(plan, *, strict=False):
    require(isinstance(plan, dict) and set(plan) - {"policy"} == {"features", "queries"},
            "expected features and queries")
    require(not strict or isinstance(plan.get("policy"), dict), "v2.5 policy required")
    features = plan["features"]
    feature_index(features)
    guard = Guard(plan)
    queries = plan["queries"]
    require(isinstance(queries, list) and queries, "no queries")
    matrix, issues, covered, seen = {}, [], set(), {}
    for row in queries:
        groups, index = feature_index(features)
        keys = {"id", "targets", "query", "authority", "types", "active", "near", "anchors", "tier", "route"}
        require(isinstance(row, dict) and set(row) <= keys, "unsupported query property")
        name = row.get("id")
        require(strings([name]) and name not in matrix, "missing or duplicate query ID")
        targets = row.get("targets")
        require(isinstance(targets, list) and targets and all(strings(t) for t in targets),
                f"{name}: expected alternatives of required feature IDs")
        wanted = [set(t) for t in targets]
        require(all(t <= groups.keys() for t in wanted), f"{name}: unknown feature")
        require(isinstance(row.get("query"), str), f"{name}: missing query")
        for field in ("authority", "types"):
            require(field not in row or strings(row[field]), f"{name}: expected {field} list")
        require(isinstance(row.get("active", False), bool), f"{name}: expected boolean active")
        try:
            tree = validate(row["query"], row.get("authority"), row.get("types"),
                            row.get("active", False))
            anchors, pairs = requirements(row, features, groups, index)
            branches = paths(tree, index, pairs)
            if anchors and any(not any(alt <= p for alt in anchors) for p in branches):
                issues.append(f"{name}: path lacks an approved topic anchor")
            for a, b, field, limit, token in pairs:
                if any(a in p and b in p and token not in p and
                       (groups[a[0]] - {m for *_, m in pairs}) <= p for p in branches):
                    issues.append(f"{name}: check {a[0]} groups {a[1]+1}/{b[1]+1} "
                                  f"in {field} for required proximity {limit}")
            guard.check(row, tree)
            matches = [{f for f, req in groups.items() if req <= path}
                       for path in branches]
        except ValueError as exc:
            raise ValueError(f"{name}: {exc}") from exc
        if tree in seen:
            issues.append(f"{name}: duplicate of {seen[tree]}")
        seen[tree] = name
        if any(not any(t <= match for t in wanted) for match in matches):
            issues.append(f"{name}: positive path bypasses target")
        declared = set.union(*wanted)
        for target in wanted:
            if not any(target <= match for match in matches):
                issues.append(f"{name}: missing combination {sorted(target)}")
            elif not any(match & declared == target for match in matches):
                issues.append(f"{name}: no independent path for {sorted(target)}")
            else:
                covered.update(target)
        matrix[name] = {f: "all" if all(f in m for m in matches) else
                        "some" if any(f in m for m in matches) else "none" for f in groups}
    missing = groups.keys() - covered
    if missing:
        issues.append(f"uncovered required features: {sorted(missing)}")
    issues.extend(guard.finish())
    return {"status": "REVIEW" if issues else "STATIC OK", "coverage": matrix, "issues": issues,
            "warnings": guard.warnings, "weakest": guard.witnesses,
            "profile": "2.5" if guard.policy else "legacy"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", nargs="?", default="-", help="UTF-8 JSON or stdin")
    parser.add_argument("--strict", action="store_true", help="require the V2.5 precision policy")
    args = parser.parse_args()
    try:
        result = review(json.loads(read_input(args.plan)), strict=args.strict)
    except (ValueError, OSError, RecursionError) as exc:
        print("REVIEW:", exc, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    sys.exit(main())
