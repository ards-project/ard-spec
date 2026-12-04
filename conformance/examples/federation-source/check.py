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


rows = [(c["name"], load(c["response"])["results"], c["reads"], c["expect"]) for c in load("cases.json")["cases"]]

A_RESULTS = load("1-a-own-read.json")["results"]
B, ID = "https://registry-b.example/ard/", A_RESULTS[0]["identifier"]
rows += [
    ("8  reference merge: B relays", merge(A_RESULTS, B, {}), "reads.json", "CONSISTENT"),
    ("9  reference merge: B re-scores", merge(A_RESULTS, B, {}, rescore=lambda r: 74), "reads.json", "CONSISTENT"),
    ("10 reference merge: B re-reads and re-scores",
     merge(A_RESULTS, B, {ID: "2026-12-03T17:20:00Z"}, rescore=lambda r: 88), "reads-with-b.json", "CONSISTENT"),
]

bad = 0
for name, results, reads, expect in rows:
    got = verdict(results, load(reads)["reads"])
    ok = got == expect
    bad += not ok
    print(("ok  " if ok else "FAIL") + "  " + name.ljust(50) + got)
print(f"{len(rows) - bad} of {len(rows)} cases gave the expected result")
sys.exit(1 if bad else 0)
