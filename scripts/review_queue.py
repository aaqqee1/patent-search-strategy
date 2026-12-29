"""Prioritize comparable publication exports without dropping versions or guessing missing IDs."""
import argparse
from collections import defaultdict
import json

from query_formatter import read_input
from search_audit import doc, need, text

BUCKETS = ("core", "supplement", "description")
LABELS = {"relevant", "cross_industry", "wrong_mechanism", "unknown"}
CONTEXT = ("platform", "snapshot", "scope", "filters", "target", "unit")


def keyed(data, field):
    raw = data.get(field, {})
    need(isinstance(raw, dict), "expected object for " + field)
    mapped = {doc(k): v for k, v in raw.items()}
    need(len(mapped) == len(raw), "duplicate normalized ID in " + field)
    return mapped


def fraction(hits, total, unknown):
    return dict(numerator=hits, denominator=total,
                rate=hits / total if total else None, unknown=unknown)


def review(data):
    """One target, multiple routes. Inputs are successful exports, not planned queries."""
    text(data, *CONTEXT)
    need(data.get("comparable") is True and data["unit"] == "publication",
         "confirm one comparable scope, snapshot and publication unit")
    budget = data.get("budget")
    need(budget is None or type(budget) is int and budget > 0, "bad publication budget")
    seeds = data.get("positives", [])
    need(isinstance(seeds, list), "expected positive ID list")
    positives = {doc(x) for x in seeds}
    labels, families = keyed(data, "labels"), keyed(data, "families")
    for k, value in labels.items():
        need(value in LABELS, "bad label for " + k)
        need(k not in positives or value in ("relevant", "unknown"), "conflicting control " + k)
    need(all(isinstance(f, str) and f.strip() for f in families.values()), "bad family ID")
    groups = defaultdict(list)
    names = set()
    need(isinstance(data["runs"], list), "expected run list")
    for run in data["runs"]:
        text(run, "id", "bucket")
        name, layer = run["id"], run["bucket"]
        need(name not in names and layer in BUCKETS, "duplicate run or invalid bucket")
        names.add(name)
        need(run.get("status", "success") == "success", "use successful exports only")
        need(run.get("comparable", True) is True and
             all(run.get(k, data[k]) == data[k] for k in CONTEXT), "incomparable run " + name)
        count, full = run["hits"], run["complete"]
        need(isinstance(run["ids"], list) and type(full) is bool, "missing coverage")
        ids = [doc(x) for x in run["ids"]]
        need(len(set(ids)) == len(ids), "repeated ID within export " + name)
        need(count is None or type(count) is int and count >= len(ids), "invalid hit count")
        need(not full or count == len(ids), "cannot certify complete run " + name)
        groups[layer].append((name, ids, full))
    need(groups["core"], "missing core export")

    def quality(ids, full, prior_full, *, difference=False):
        found = positives.intersection(ids)
        missing = positives - found if full else set()
        unresolved = positives - found - missing
        judged = [x for x in ids if labels.get(x, "unknown") != "unknown"]
        def measure(label):
            return fraction(sum(labels[x] == label for x in judged),
                            len(judged), len(ids) - len(judged))
        relevant = [x for x in judged if labels[x] == "relevant"]
        result = dict(cross_industry=measure("cross_industry"),
                      wrong_mechanism=measure("wrong_mechanism"))
        if not difference:
            result.update(positives=fraction(len(found), len(found | missing), len(unresolved)),
                          missing_positive=sorted(missing), unknown_positive=sorted(unresolved))
        if prior_full is not None:
            incremental = [x for x in relevant if x not in seen]
            result["new_relevant"] = incremental if prior_full else None
            result["provisional_new_relevant"] = [] if prior_full else incremental
        return result

    layers, branches, sources = {}, {}, defaultdict(list)
    seen, seen_families = set(), set()
    prior_full = True
    alerts = []

    def workload(tag, ids, exact):
        if budget is not None and len(ids) > budget:
            alerts.append(tag + ": inspect overlap, narrow or split, then retest controls")
        return dict(observed=len(ids), exact=exact, budget=budget)

    for layer in BUCKETS:
        if layer not in groups:
            continue
        previous = None if layer == "core" else prior_full
        combined = {}
        layer_full = True
        for name, ids, full in groups[layer]:
            layer_full &= full
            for key in ids:
                sources[key].append(name)
                combined[key] = None
            net = [key for key in ids if key not in seen]
            branches[name] = dict(bucket=layer, complete=full, overlap=len(ids) - len(net),
                                  net=workload("run " + name, net, full and prior_full),
                                  quality=quality(ids, full, previous))
        first, rest = [], []
        for key in combined:
            if key in seen:
                continue
            family = families.get(key)
            (rest if family in seen_families else first).append(key)
            if family is not None:
                seen_families.add(family)
        queue = first + rest
        cumulative = seen.union(combined)
        exact = prior_full and layer_full
        # A later partial export limits totals, a partial baseline also clouds novelty.
        layers[layer] = dict(
            complete=layer_full, baseline_complete=previous,
            queue=queue, net=workload(layer, queue, exact),
            overlap=len(combined) - len(queue),
            quality=quality(queue, exact, previous, difference=True),
            cumulative=quality(sorted(cumulative), exact, None))
        seen = cumulative
        prior_full = exact
    return dict(context={k: data[k] for k in CONTEXT}, layers=layers, branches=branches,
                sources=dict(sources), unique_observed=len(seen), complete=prior_full,
                alerts=alerts, limits="Observed publications only. Partial baselines give provisional differences.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-")
    try:
        print(json.dumps(review(json.loads(read_input(parser.parse_args().input))),
                         ensure_ascii=False, indent=2))
    except (KeyError, ValueError, TypeError, AttributeError, OSError, RecursionError) as error:
        parser.exit(1, "REVIEW: " + str(error) + "\n")
