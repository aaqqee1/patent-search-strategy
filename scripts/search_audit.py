"""Recompute known controls for comparable runs. Local JSON only, no corpus estimates."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def text(row, *names):
    for name in names:
        need(isinstance(row.get(name), str) and row[name].strip(), "missing " + name)


def normalize_us_slash(value):
    """Recognize one US pre-grant publication, never join arbitrary identifiers."""
    need(isinstance(value, str), "expected publication ID")
    if "/" not in value:
        return value
    match = re.fullmatch(r"US\s*([0-9]{4})\s*/\s*([0-9]{7})\s*(A[129]|P[149])",
                         value.strip().upper())
    need(match and int(match[1]) >= 2001 and int(match[2]) > 0,
         "expected US YYYY/NNNNNNN with publication kind, check for an application serial number")
    return "US" + "".join(match.groups())


def doc(value):
    key = re.sub(r"[\s,.-]", "", normalize_us_slash(value)).upper()
    need(re.fullmatch(r"[A-Z]{2}(?:RE|PP|D)?[0-9]+[A-Z][0-9]?", key),
         "use full publication ID and kind, manually review other identifiers")
    return key


def audit(data):
    """One scope, one branch, fixed controls. Never use paginated absence as a miss."""
    text(data, "branch", "scope", "platform", "snapshot", "baseline", "capability", "limits")
    original = data["original"]
    if original is not None:
        text(data, "original")
    controls = {}
    for row in data["controls"]:
        key = doc(row["id"])
        text(row, "reason", "source")
        need(key not in controls and row["label"] in ("positive", "negative", "boundary"),
             "duplicate or invalid control")
        controls[key] = row["label"]
    out, previous, seen = {}, None, set()
    need(isinstance(data["runs"], list) and data["runs"], "empty run list")
    for r in data["runs"]:
        text(r, "id", "filters", "reason", "status", "notes")
        tag, state = r["id"], r["status"]
        need(tag not in out and state in {"success", "failed", "uncertain", "not-run"}, "bad run")
        out[tag] = {"status": state}
        if state == "not-run":
            need(r["submitted"] is None and r["time"] is None, "plan cannot claim submission")
            text(r, "proposal")
        else:
            text(r, "time")
            datetime.fromisoformat(r["time"].replace("Z", "+00:00"))
            if not isinstance(r["submitted"], dict):
                text(r, "submitted")
            need(r["submitted"], "empty submitted parameters")
            if r["reason"] in ("无改动", "unchanged"):
                need(r["submitted"] == (original or data["baseline"]), "changed submission")
        hits, retrieved, reviewed = (r[k] for k in ("hits", "retrieved", "reviewed"))
        known = [n for n in (hits, retrieved, reviewed) if n is not None]
        need(type(r["complete"]) is bool and isinstance(r["ids"], list), "bad coverage")
        if state != "success":
            need(not known and not r["complete"] and not r["ids"], "no counts on unconfirmed run")
            continue
        need(all(type(n) is int and n >= 0 for n in known) and known == sorted(known, reverse=True),
             "invalid counts")
        ids = {doc(v) for v in r["ids"]}
        need(retrieved is not None and retrieved == len(r["ids"]), "retrieved/ID mismatch")
        need(not r["complete"] or hits == retrieved == len(ids), "incomplete or duplicate results")
        result = out[tag]
        result["unique"] = len(ids)
        result["first_seen"] = sorted(ids - seen)
        seen.update(ids)
        result["controls"] = {}
        for label in ("positive", "negative", "boundary"):
            group = {k for k, v in controls.items() if v == label}
            found = group & ids
            missing = group - ids if r["complete"] else set()
            unknown = group - found - missing
            result["controls"][label] = dict(found=sorted(found), missing=sorted(missing),
                                            unknown=sorted(unknown), known=len(found | missing))
        if previous:
            base, before = previous
            diff = before - ids
            result["compared_to"] = base
            result["lost_positive" if r["complete"] else "unconfirmed_positive"] = sorted(
                k for k in diff if controls.get(k) == "positive")
        previous = tag, ids
    return {"branch": data["branch"], "runs": out, "observed_union": sorted(seen)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="-")
    name = parser.parse_args().input
    try:
        raw = sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
        print(json.dumps(audit(json.loads(raw.decode("utf-8-sig"))), ensure_ascii=False, indent=2))
    except (KeyError, ValueError, TypeError, AttributeError, OSError) as error:
        parser.exit(1, "REVIEW: " + str(error) + "\n")
