"""Inspect positive Boolean paths. Witnesses are alternatives, not estimated hit counts."""
import re
from functools import lru_cache
from query_validator import SCOPES
from search_audit import normalize_us_slash

TEXT = {"TTL", "TAC", "CLMS", "TACD"}
CLASS = {"CPC", "IPC"}
GENERIC = set("connect engage slot groove channel receive attach mount protrusion bracket "
              "member portion part body fasten couple insert support hole recess assembly "
              "piece element structure device unit surface open position projection "
              "connector connection connecting connected engagement engaged engaging slotted "
              "grooved receiving received receiver attachment attached attaching mounted mounting "
              "coupling coupled insertion inserted opening fastener fastening projecting "
              "protruding supporting supported".split())
# A complete generic word or a normal inflection stem is stronger evidence
# than a prefix shared with a different word (port* also matches portion).
GENERIC_ROOTS = GENERIC | {w[:-1] for w in GENERIC if w.endswith("e")}
TITLE_RISK = {"case", "stand", "pod", "modular enclosure"}
PLAIN = {"post", "column", "wall", "panel", "upright", "bar", "rail", "rod", "plate", "frame"}
AMBIGUOUS = TITLE_RISK | {"shed", "table", "cabinet", "frame"}
SHAPE = re.compile(r"^(?:[a-z][ -]?(?:shaped|shape|section|profile|channel)|three[ -]way|三叉通|[a-z][型形])\b")
CAP = 65536


@lru_cache(maxsize=8192)
def clean(t):
    return " ".join(t.strip('"').casefold().split())


def stems(t, words):
    word = clean(t)
    base = word.removesuffix("*")
    if base in words or (base.endswith("s") and base[:-1] in words):
        return True
    return word.endswith("*") and any(x.startswith(base) for x in words)


@lru_cache(maxsize=8192)
def generic(t):
    word = clean(t.split(":", 1)[-1])
    if not word.endswith("*"):
        return stems(word, GENERIC)
    base = word[:-1]
    return base in GENERIC_ROOTS or (base.endswith("s") and base[:-1] in GENERIC)


@lru_cache(maxsize=8192)
def prefix_collision(t):
    """Report a possible match, without asserting the user's intended meaning."""
    word = clean(t.split(":", 1)[-1])
    if not word.endswith("*") or generic(word):
        return ()
    return tuple(sorted(w for w in GENERIC if w.startswith(word[:-1])))


def weak(t):
    return generic(t) or bool(prefix_collision(t))


def physical_term(t, products):
    field, sep, term = clean(t).partition(":")
    if sep and field.upper() not in TEXT:
        return None
    term = term if sep else field
    return term if term not in products else None


def branches(tree):
    """Retain actual literals and proximity pairs. Ignore filters and NOT RHS as evidence."""
    op, a, b = tree
    if op == "term":
        return {((), ())} if a in SCOPES else {(((a, clean(b)),), ())}
    left = branches(a)
    if op == "NOT":
        return left
    right = branches(b)
    if op == "OR":
        rows = left | right
    else:
        if len(left) * len(right) > CAP:
            raise ValueError("more than 65536 literal paths, check smaller branches separately")
        rows = set()
        for x, px in left:
            for y, py in right:
                # Only simple binary pairs are reliable positioning evidence.
                near = ((x[0], op.upper(), y[0]),) if op.startswith("$") and len(x) == len(y) == 1 else ()
                rows.add((tuple(sorted(set(x + y))), tuple(sorted(set(px + py + near)))))
    if len(rows) > CAP:
        raise ValueError("more than 65536 literal paths, check smaller branches separately")
    return rows


def groups_ok(value):
    return isinstance(value, list) and bool(value) and all(
        isinstance(g, list) and g and all(isinstance(t, str) and t.strip() for t in g) for g in value)


def parse_policy(policy, features):
    if policy is None:
        return
    if not isinstance(policy, dict) or set(policy) - {
            "mode", "products", "contexts", "goals", "classes", "ambiguous"}:
        raise ValueError("invalid precision policy")
    if policy.get("mode") not in ("screen", "standard", "focused", "broad", "map"):
        raise ValueError("expected screen/standard/focused/broad/map")
    for name in ("products", "ambiguous"):
        terms = policy.get(name, [] if name == "ambiguous" else None)
        if not isinstance(terms, list) or (terms and not groups_ok([terms])):
            raise ValueError("declare " + name + " as a list")
    choices = policy.get("contexts", [])
    if not isinstance(choices, list) or not all(groups_ok(c) and len(c) >= 2 for c in choices):
        raise ValueError("each domain context needs at least two groups")
    goals = policy.get("goals")
    if not isinstance(goals, dict) or set(goals) != set(features):
        raise ValueError("declare a source and specific groups per feature")
    for key, goal in goals.items():
        if not isinstance(goal, dict) or set(goal) != {"source", "specific"} or not (
                isinstance(goal["source"], str) and goal["source"].strip() and
                isinstance(goal["specific"], list) and all(
                    type(i) is int and 1 <= i <= len(features[key]) for i in goal["specific"])):
            raise ValueError("check source and one-based specific group indices for " + key)
    if not isinstance(policy.get("classes", {}), dict):
        raise ValueError("classes must map field:code to evidence")


def grounded(evidence):
    if not (isinstance(evidence, dict) and evidence.get("relevant") is True and
            all(isinstance(evidence.get(k), str) and evidence[k].strip()
                for k in ("publication", "pin", "definition"))):
        return False
    try:
        key = normalize_us_slash(evidence["publication"])
    except ValueError:
        return False
    return bool(re.fullmatch(r"[A-Z]{2}[A-Z0-9]*\d[A-Z]\d?", key))


def labelled(atom):
    return atom[0] + ":" + atom[1]


def witness(row, problems):
    atoms, near = row
    return dict(terms=list(map(labelled, atoms)),
                pairs=[f"{labelled(x)} {op} {labelled(y)}" for x, op, y in near],
                review=sorted(problems))


class Guard:
    def __init__(self, plan):
        self.policy = policy = plan.get("policy")
        self.features = plan["features"]
        parse_policy(policy, self.features)
        self.products = {clean(t) for t in (policy or {}).get("products", [])}
        custom = {clean(t) for t in (policy or {}).get("ambiguous", [])}
        self.ambiguous = AMBIGUOUS | custom
        self.title_risk = TITLE_RISK | custom
        self.warnings = []
        self.contexts = [[{clean(t) for t in g} for g in ctx]
                         for ctx in (policy or {}).get("contexts", [])]
        self.local, self.independent = set(), set()
        self.evidence = (policy or {}).get("classes", {})
        self.witnesses, self.issues = {}, []

    def check(self, row, tree):
        name = row["id"]
        route, tier = row.get("route"), row.get("tier")
        goals = {k for target in row["targets"] for k in target}
        strict = self.policy is not None
        issues = set()
        if strict:
            if route not in ("product", "local", "mechanism", "classification", "design"):
                raise ValueError("missing or unknown route")
            if tier not in ("core", "supplement", "description"):
                raise ValueError("missing or unknown tier")
            if route == "design" and row.get("types") != ["D"]:
                raise ValueError("separate design search with type D")
            if route in ("classification", "mechanism") and tier == "core":
                issues.add("keep cross-product or classification results separate")
            if route in ("product", "local") and not self.products:
                issues.add("declare product names or use the mechanism route")
            if route == "local":
                self.local.update(goals)
            if route in ("mechanism", "local", "classification"):
                if not row.get("anchors"):
                    issues.add("declare physical anchors for a targeted branch")
                for anchor in row.get("anchors", []):
                    if not any(all(physical_term(t, self.products) and not weak(t)
                                   for t in group) for group in anchor):
                        issues.add("anchor can be satisfied by product, metadata or generic words alone")
                for key in goals:
                    if not self.policy["goals"][key]["specific"]:
                        issues.add(f"{key} needs a distinguishing group")
        required = {k: [{clean(t) for t in group} for group in self.features[k]] for k in goals}
        for key in goals:
            specific = set(self.policy["goals"][key]["specific"]) if strict else set()
            for j, group in enumerate(self.features[key], 1):
                words = {clean(t.split(":", 1)[-1]) for t in group}
                shape = any(SHAPE.match(t) for t in words)
                if (j in specific or shape) and any(map(generic, words)):
                    issues.add(f"{key}.{j} generic term offered as a specific synonym")
                if shape and any(map(prefix_collision, words)):
                    issues.add(f"{key}.{j} ambiguous wildcard cannot replace a shape")

        paths = branches(tree)
        vocab = {t for atoms, _ in paths for f, t in atoms if f in TEXT}
        ambiguous_terms = {t for t in vocab if stems(t, self.ambiguous)}
        risky_titles = {t for t in vocab if stems(t, self.title_risk)}
        notes = set()
        for t in sorted(vocab):
            clash = prefix_collision(t)
            if clash:
                tip = "use port OR ports for an interface" if t == "port*" else "check the intended stem"
                notes.add(f"{t} also matches {', '.join(clash[:3])}, {tip}")
            if t == "part*":
                notes.add("part* matches generic part, use partition* if a divider is intended")
        informative = {t for t in vocab - self.products if not generic(t)}
        distinctive = {t for t in informative if not prefix_collision(t) and not stems(t, PLAIN)}
        weakest = []
        for path in paths:
            atoms, near = path
            bad = set()
            words = {t for f, t in atoms if f in TEXT}
            fields = {f for f, _ in atoms}
            keys = words | {labelled(a).casefold() for a in atoms}
            products = words & self.products
            titles = {t for f, t in atoms if f == "TTL" and t in risky_titles}
            ambiguous = {t for f, t in atoms if t in ambiguous_terms and f in TEXT - {"TTL"}}
            # Technical product titles need context. Do not force claims-style
            # constraints into design searches or infer roles from legacy inputs.
            if strict:
                ambiguous |= titles
            else:
                ambiguous |= titles & {"modular enclosure"}
            if titles and (not strict or route == "design"):
                notes.add("check ambiguous title manually: " + ", ".join(sorted(titles)))
            # A component (e.g. frame) is not automatically a product name.
            if strict:
                ambiguous &= self.products
            if ambiguous and route != "design":
                context = {t for f, t in atoms if f in ("TAC", "CLMS", "TTL")
                           and t not in self.products and not weak(t)}
                if not any(all(g & context for g in ctx) and
                           len(set().union(*(g & context for g in ctx))) >= 2 for ctx in self.contexts):
                    bad.add("ambiguous product without physical context: " + ", ".join(sorted(ambiguous)))
                    if ambiguous & titles:
                        notes.add("use a specific product phrase or two physical context groups on this path")
            if strict and route != "design":
                if "TACD" in fields and tier != "description":
                    bad.add("separate TACD as description backfill")
                if tier == "description" and "TACD" not in fields:
                    bad.add("description path missing TACD")
                if route in ("local", "product") and not products:
                    bad.add("missing declared product on this path")
                if route in ("mechanism", "classification") and products:
                    bad.add("independent branch still requires product")
                if route == "classification" and not fields & CLASS:
                    bad.add("classification route lacks classification")
                for f, code in atoms:
                    if f in CLASS and not grounded(self.evidence.get(f + ":" + code.upper())):
                        bad.add("need verified seed and definition for " + f + ":" + code.upper())
                if route in ("mechanism", "local", "classification") or fields & CLASS:
                    physical = words - self.products
                    if len(physical) < 2 or not physical & distinctive:
                        bad.add("missing physical term combination")
                    active = {k for k in goals if all(g & keys for g in required[k])}
                    if not any(set(target) <= active for target in row["targets"]):
                        bad.add("missing target combination")
                    strong = set()
                    for key in active:
                        hit = set()
                        for j in self.policy["goals"][key]["specific"]:
                            valid = {physical_term(t, self.products) for t in required[key][j-1] & keys}
                            if not valid & informative:
                                bad.add(f"missing specific group {key}.{j}")
                            hit |= valid & distinctive
                        if not hit:
                            bad.add(f"{key} needs a distinguishing physical term")
                        strong.update(hit)
                    if route in ("mechanism", "classification") and tier != "description":
                        # A product name cannot supply the physical pairing.
                        tight = any(x[0] == y[0] and x[0] in ("CLMS", "TAC") and
                                    x[1] != y[1] and x[1] in physical and y[1] in physical
                                    and (x[1] in strong or y[1] in strong)
                                    and op != "$WS" and int(op[2:]) <= 12 for x, op, y in near)
                        # Paired literal phrases in the claims already encode local order.
                        phrases = {t for f, t in atoms if f == "CLMS" and " " in t and t in physical}
                        if not tight and not (len(phrases) >= 2 and phrases & strong):
                            bad.add("independent route needs a tight physical pair or paired claims phrases")
                        if not bad:
                            self.independent.update(active)
            issues.update(bad)
            # Rank failing paths first, then prefer fewer specific words and shorter witnesses.
            score = (not bool(bad), len((words & informative) - ambiguous_terms), len(atoms), path)
            if len(weakest) < 3 or score < weakest[-1][0]:
                weakest.append((score, witness(path, bad)))
                weakest.sort(key=lambda item: item[0])
                del weakest[3:]
        self.warnings.extend(f"{name}: {note}" for note in sorted(notes))
        self.witnesses[name] = [item for _, item in weakest]
        self.issues.extend(f"{name}: {msg}" for msg in sorted(issues))

    def finish(self):
        if self.policy and self.policy["mode"] != "focused" and len(self.local) >= 2:
            if not self.local.intersection(self.independent):
                self.issues.append("shared product gate: add an independent physical route for a local goal")
        return self.issues
