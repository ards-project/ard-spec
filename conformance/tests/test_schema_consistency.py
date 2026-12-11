#!/usr/bin/env python3
"""ard-entry.schema.json and ard.cddl declare the same members (Appendix D.1).

Both files are edited by hand, and the JSON Schema is authoritative. This compares
the members each one names, and which are required, so a rename or an addition in
one file that misses the other fails here. It needs no CDDL tool: the CDDL rules it
reads are simple enough to parse with a regular expression.

The entry is compared across three files, because `ard-entry` is an unwrap:
ard.cddl names only `ard-entry-local` and pulls the rest in from `CatalogEntry` in
ai-catalog.cddl, so the entry's CDDL member set is the union of the two. Where the
union and the JSON Schema disagree, the difference is declared in ENTRY_EXCEPTIONS
below, and test_entry asserts the differences are exactly those: a fourth one fails
here rather than passing unnoticed.
"""

import json
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO_ROOT / "spec" / "schemas" / "ard-entry.schema.json").read_text(encoding="utf-8"))["$defs"]
CDDL = (REPO_ROOT / "spec" / "schemas" / "ard.cddl").read_text(encoding="utf-8")
AI_CATALOG_CDDL = (REPO_ROOT / "spec" / "schemas" / "ai-catalog.cddl").read_text(encoding="utf-8")
OPENAPI = (REPO_ROOT / "spec" / "schemas" / "ard.openapi.yaml").read_text(encoding="utf-8")
MEMBER = re.compile(r'^(\?\s*)?"?([@\w]+)"?\s*(?:\^\s*)?(?::|=>)\s*(.*?),?$')

# The entry's JSON Schema and its CDDL do not agree, and these are the only places
# they may differ. Each is a decision that is open, not an oversight, so the test
# states it instead of resolving it by editing either file.
#
# E1 identifier: ard-entry.schema.json pins identifier to the urn:air pattern of
#    Appendix C; CatalogEntry types it `text`. An unwrap admits no duplicate member,
#    so ard.cddl cannot restate identifier beside ~CatalogEntry, and ARD's CDDL
#    therefore no longer carries the pattern. Whether ARD keeps it is ards-project/
#    ard-spec issue 112, open. The pattern itself is still tested, against the JSON
#    Schema and the conformance tool, in test_urn_identifiers.py.
# E2 displayName: ArdEntry.required lists displayName; CatalogEntry has it optional.
#    Relaxing ARD's MUST is its own open proposal.
# E3 publisher, digest, trustManifests, extensions: named by CatalogEntry and so
#    reachable through the unwrap, not enumerated by ard-entry.schema.json.
#    EntryFields sets additionalProperties: true, so the JSON Schema admits them as
#    unconstrained extras; the two files differ in what they describe, not in what
#    they accept.
ENTRY_EXCEPTIONS = {
    "identifier_type": ("E1", "text"),
    "display_name_required": ("E2", {"schema": True, "cddl": False}),
    "catalog_only_members": ("E3", ["digest", "extensions", "publisher", "trustManifests"]),
}


def _members(name, text, source):
    """Members of a CDDL map or group rule, as {name: (required, type)}."""
    match = re.search(r"^" + re.escape(name) + r" = [({]\n(.*?)^[)}]", text, re.S | re.M)
    if match is None:
        raise AssertionError(f"rule {name} not found in {source}")
    members = {}
    for line in match.group(1).splitlines():
        found = MEMBER.match(line.split(";")[0].strip())
        if found:
            members[found.group(2)] = (not found.group(1), found.group(3).strip())
    return members


def _rule(name):
    """Members of a rule in ard.cddl, as {name: required}."""
    return {member: required for member, (required, _) in _members(name, CDDL, "ard.cddl").items()}


def _group_choice(name, text, source):
    """The member names of a `(a: x // b: y)` choice written inside a rule."""
    match = re.search(r"^" + re.escape(name) + r" = [({]\n(.*?)^[)}]", text, re.S | re.M)
    if match is None:
        raise AssertionError(f"rule {name} not found in {source}")
    found = re.search(r"\(\s*(\w+)\s*:[^/]*//\s*(\w+)\s*:", match.group(1))
    if found is None:
        raise AssertionError(f"rule {name} in {source} has no group choice")
    return sorted(found.groups())


def _openapi_result_required(name):
    """The `required` list of the result schema `name` in ard.openapi.yaml.

    Read with a regular expression rather than a YAML parser: the suite runs under
    `python3 -S`, so it may import nothing outside the standard library. The list taken
    is the first one after the schema's `$ref` to EntryFields, which is the item's own.
    """
    block = re.search(r"^    " + re.escape(name) + r":\n(.*?)(?=^    \S)", OPENAPI, re.S | re.M)
    if block is None:
        raise AssertionError(f"schema {name} not found in ard.openapi.yaml")
    text = block.group(1)
    anchor = text.find("$defs/EntryFields'")
    if anchor < 0:
        raise AssertionError(f"schema {name} no longer references EntryFields")
    found = re.search(r"^(\s*)required:\n((?:\1  - \w+\n)+)", text[anchor:], re.M)
    if found is None:
        raise AssertionError(f"schema {name} has no required list after its EntryFields reference")
    return sorted(re.findall(r"- (\w+)", found.group(2)))


# The url-or-data choice as the two result schemas write it. CatalogEntry states it as a
# CDDL group choice, which JSON Schema has no equivalent of, so it is spelled out twice.
POINTER_CHOICE = re.compile(
    r"oneOf:\n"
    r"\s*- required: \[url\]\n\s*not:\n\s*required: \[data\]\n"
    r"\s*- required: \[data\]\n\s*not:\n\s*required: \[url\]"
)


def _schema(obj):
    """Members of a JSON Schema object, as {name: required}."""
    required = set(obj.get("required", []))
    return {name: name in required for name in obj["properties"]}


class SchemaConsistencyTests(unittest.TestCase):
    def assert_same(self, schema, cddl):
        self.assertEqual(sorted(schema), sorted(cddl), "member names differ")
        self.assertEqual(schema, cddl, "required members differ")

    def _entry_sides(self):
        """The entry's members as the JSON Schema and as the CDDL union state them."""
        schema = _schema(SCHEMA["EntryFields"])
        schema.update({name: True for name in SCHEMA["ArdEntry"]["required"]})
        local = _members("ard-entry-local", CDDL, "ard.cddl")
        catalog = _members("CatalogEntry", AI_CATALOG_CDDL, "ai-catalog.cddl")
        delivery = _group_choice("CatalogEntry", AI_CATALOG_CDDL, "ai-catalog.cddl")
        self.assertEqual(delivery, ["data", "url"], "CatalogEntry should carry the url/data choice")
        # url and data are each optional on their own; the choice requires exactly one,
        # as do ArdEntry.oneOf and §4.3.
        cddl = {name: required for name, (required, _) in {**local, **catalog}.items()}
        cddl.update({name: False for name in delivery})
        return schema, cddl, {**local, **catalog}

    def test_entry_unwrap_names_no_member_catalog_entry_already_names(self):
        # ~CatalogEntry admits no duplicate member, required or optional: the reference
        # Ruby tool rejects a valid entry if one is restated. This is what forces E1.
        local = _members("ard-entry-local", CDDL, "ard.cddl")
        catalog = _members("CatalogEntry", AI_CATALOG_CDDL, "ai-catalog.cddl")
        self.assertEqual(sorted(set(local) & set(catalog)), [], "ard-entry-local duplicates a CatalogEntry member")

    def test_entry(self):
        schema, cddl, types = self._entry_sides()
        self.assertEqual(
            sorted(set(schema) - set(cddl)),
            [],
            "ard-entry.schema.json names a member neither ard-entry-local nor CatalogEntry has",
        )
        self.assertEqual(
            sorted(set(cddl) - set(schema)),
            ENTRY_EXCEPTIONS["catalog_only_members"][1],
            "the CatalogEntry members ard-entry.schema.json does not enumerate are no longer exactly E3",
        )
        shared = set(schema) & set(cddl)
        differ = {name: {"schema": schema[name], "cddl": cddl[name]} for name in shared if schema[name] != cddl[name]}
        self.assertEqual(
            differ,
            {"displayName": ENTRY_EXCEPTIONS["display_name_required"][1]},
            "required members differ somewhere other than E2",
        )

    def test_entry_identifier_disagreement_is_still_e1(self):
        # The JSON Schema pins the urn:air pattern and the CDDL cannot, so this asserts
        # the disagreement rather than hiding it. Restoring a constraint to either side
        # fails here, which is the point: E1 is issue 112's to close.
        _, _, types = self._entry_sides()
        self.assertEqual(types["identifier"][1], ENTRY_EXCEPTIONS["identifier_type"][1])
        pattern = SCHEMA["EntryFields"]["properties"]["identifier"].get("pattern")
        self.assertTrue(pattern and pattern.startswith("^urn:air:"), "the JSON Schema no longer pins urn:air")
        self.assertTrue(
            SCHEMA["EntryFields"].get("additionalProperties") is True,
            "EntryFields is no longer open, so E3's extras would now be rejected",
        )

    def test_result_requirements_match_catalog_entry(self):
        # ADR-0012: a result is a CatalogEntry. ard.cddl says so with an unwrap, which
        # cannot drift; the OpenAPI restates the same requirement by hand, so this is
        # where that restatement is pinned. A required member added to CatalogEntry
        # fails here until the OpenAPI follows.
        catalog = _members("CatalogEntry", AI_CATALOG_CDDL, "ai-catalog.cddl")
        required = sorted(name for name, (is_required, _) in catalog.items() if is_required)
        self.assertEqual(required, ["identifier", "type"], "CatalogEntry's required members changed")
        self.assertEqual(
            _group_choice("CatalogEntry", AI_CATALOG_CDDL, "ai-catalog.cddl"),
            ["data", "url"],
            "CatalogEntry no longer carries the url/data choice",
        )
        self.assertEqual(_openapi_result_required("SearchResultItem"), sorted(required + ["score", "source"]))
        self.assertEqual(_openapi_result_required("ListResponse"), required)
        self.assertEqual(len(POINTER_CHOICE.findall(OPENAPI)), 2, "both result schemas need the url/data choice")

    def test_results_unwrap_catalog_entry(self):
        # The grammar side of the same decision: the result group is the unwrap alone, so
        # no member list sits beside it to drift. Restating one fails here.
        self.assertRegex(CDDL, r"(?m)^result-entry-fields = \( ~CatalogEntry \)$", "the result group is no longer the bare unwrap")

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
