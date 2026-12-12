#!/usr/bin/env python3
"""ard-entry.schema.json and ard.cddl declare the same members (Appendix D.1).

Both files are edited by hand, and the JSON Schema is authoritative. This compares
the members each one names, and which are required, so a rename or an addition in
one file that misses the other fails here. It needs no CDDL tool: the CDDL rules it
reads are simple enough to parse with a regular expression.
"""

import json
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO_ROOT / "spec" / "schemas" / "ard-entry.schema.json").read_text(encoding="utf-8"))["$defs"]
CDDL = (REPO_ROOT / "spec" / "schemas" / "ard.cddl").read_text(encoding="utf-8")
MEMBER = re.compile(r'^(\?\s*)?"?([@\w]+)"?\s*(?:\^\s*)?(?::|=>)')


def _rule(name):
    """Members of a CDDL map or group rule, as {name: required}."""
    match = re.search(r"^" + re.escape(name) + r" = [({]\n(.*?)^[)}]", CDDL, re.S | re.M)
    if match is None:
        raise AssertionError(f"rule {name} not found in ard.cddl")
    members = {}
    for line in match.group(1).splitlines():
        found = MEMBER.match(line.split(";")[0].strip())
        if found:
            members[found.group(2)] = not found.group(1)
    return members


def _schema(obj):
    """Members of a JSON Schema object, as {name: required}."""
    required = set(obj.get("required", []))
    return {name: name in required for name in obj["properties"]}


class SchemaConsistencyTests(unittest.TestCase):
    def assert_same(self, schema, cddl):
        self.assertEqual(sorted(schema), sorted(cddl), "member names differ")
        self.assertEqual(schema, cddl, "required members differ")

    def test_entry(self):
        schema = _schema(SCHEMA["EntryFields"])
        schema.update({name: True for name in SCHEMA["ArdEntry"]["required"]})
        delivery = _rule("content-delivery")
        self.assertEqual(sorted(delivery), ["data", "url"], "content-delivery should be the url/data choice")
        # url and data are each optional on their own; §4.3 requires exactly one.
        cddl = {**_rule("ard-entry-required"), **_rule("ard-entry-descriptive"), **{name: False for name in delivery}}
        self.assert_same(schema, cddl)

    def test_trust_manifest(self):
        self.assert_same(_schema(SCHEMA["TrustManifest"]), _rule("trust-manifest"))

    def test_trust_schema(self):
        self.assert_same(_schema(SCHEMA["TrustManifest"]["properties"]["trustSchema"]), _rule("trust-schema"))

    def test_attestation(self):
        self.assert_same(_schema(SCHEMA["TrustManifest"]["properties"]["attestations"]["items"]), _rule("attestation"))

    def test_provenance(self):
        self.assert_same(_schema(SCHEMA["TrustManifest"]["properties"]["provenance"]["items"]), _rule("provenance-link"))


if __name__ == "__main__":
    unittest.main()
