#!/usr/bin/env python3
"""Does each result's `source` name a registry that actually performed the check it reports?

In #92 a maintainer agreed that `source` is the registry that indexed the entry and
produced its score. This fixture applies the same reading to a registry-asserted fact
carried in `metadata` (here, a binding check reported as metadata.binding = "manifest"):
the registry named in `source` must be one that read the publisher's manifest, at the
time the result says the check happened.

Cases 1-7 are fixed responses. Cases 8-10 run the reference merge in merge.py and check
its output, so the fixture shows a passing implementation as well as the rule.
Standard library only, no network.

  python3 check.py --all
"""
import json, pathlib, sys

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from merge import merge  # noqa: E402


def load(name):
    return json.loads((here / name).read_text())


def verdict(results, reads):
    # A read is (registry, identifier, time).
    did = {(r["registry"], i, r["at"]) for r in reads for i in r["identifiers"]}
    for r in results:
        m = r.get("metadata") or {}
        if m.get("binding") == "manifest" and (r["source"], r["identifier"], m.get("observedAt")) not in did:
            return "MISATTRIBUTED"
    return "CONSISTENT"


def shape_errors(name, results):
    # ARD 1.0 (ADR-0014, §5.3.2): a Search result is an ARD entry, so an AI Catalog entry,
    # with score and source beside it.
    errs = []
    for i, r in enumerate(results):
        where = f"{name} result {i}"
        for k in ("identifier", "type", "source"):
            if not isinstance(r.get(k), str):
                errs.append(f"{where}: '{k}' must be a string")
        if ("url" in r) == ("data" in r):
            errs.append(f"{where}: exactly one of 'url' or 'data'")
        if not (isinstance(r.get("score"), (int, float)) and 0 <= r["score"] <= 100):
            errs.append(f"{where}: 'score' must be a number from 0 to 100")
        for k, v in (r.get("metadata") or {}).items():
            if not (v is None or isinstance(v, (str, int, float, bool))):
                errs.append(f"{where}: metadata '{k}' must be a scalar")
    return errs


rows = [(c["name"], load(c["response"])["results"], c["reads"], c["expect"]) for c in load("cases.data")["cases"]]

A_RESULTS = load("1-a-own-read.data")["results"]
B, ID = "https://registry-b.example/ard/", A_RESULTS[0]["identifier"]
rows += [
    ("8  reference merge: B relays", merge(A_RESULTS, B, {}), "reads.data", "CONSISTENT"),
    ("9  reference merge: B re-scores", merge(A_RESULTS, B, {}, rescore=lambda r: 74), "reads.data", "CONSISTENT"),
    ("10 reference merge: B re-reads and re-scores",
     merge(A_RESULTS, B, {ID: "2026-12-03T17:20:00Z"}, rescore=lambda r: 88), "reads-with-b.data", "CONSISTENT"),
]

bad = 0
shape = [e for name, results, _, _ in rows for e in shape_errors(name.strip(), results)]
for e in shape:
    print("FAIL  " + e)
bad += len(shape)
print(("ok  " if not shape else "FAIL") + "  " + "every result has the ARD 1.0 result shape".ljust(50) + ("PASS" if not shape else "NO"))
for name, results, reads, expect in rows:
    got = verdict(results, load(reads)["reads"])
    ok = got == expect
    bad += not ok
    print(("ok  " if ok else "FAIL") + "  " + name.ljust(50) + got)
print(f"{len(rows) - (bad - len(shape))} of {len(rows)} cases gave the expected result")
sys.exit(1 if bad else 0)
