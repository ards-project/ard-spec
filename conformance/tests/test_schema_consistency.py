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
below, and test_entry asserts the differences are exactly those: a second one fails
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
# E1 is closed. It recorded ard-entry.schema.json pinning identifier to the urn:air
#    pattern where CatalogEntry types it `text`, which an unwrap left ard.cddl unable
#    to restate. The pattern is gone from the entry schema, the form is Appendix C's
#    convention, and the two sides agree that identifier is an unconstrained string.
#    test_urn_identifiers.py asserts the schema carries no pattern and that the
#    conformance tool reports a departure from the form.
# E2 is closed. It recorded ArdEntry.required listing displayName where CatalogEntry
#    has it optional; ARD's requirement is SHOULD (§4.2) and ArdEntry.required no
#    longer lists it, so the two sides agree and there is nothing left to declare.
# E3 extensions: named by CatalogEntry and so reachable through the unwrap, not
#    enumerated by ard-entry.schema.json. EntryFields sets additionalProperties: true,
#    so the JSON Schema admits the member as an unconstrained extra, and the catalog
#    rule types it as a map of text to any, which constrains nothing the JSON Schema
#    would catch. ARD's own namespaced terms sit at the top level under the entry's
#    `@context`, so an ARD publisher writes nothing here.
#    `publisher` and `digest` left E3 when the schema began enumerating them, with
#    Publisher requiring identifier and displayName as the pinned rule does; before
#    that, a publisher object carrying no displayName and a numeric digest passed the
#    JSON Schema while the grammar rejected them, so the two files answered differently
#    about one document. `trustManifests` left E3 earlier, when ARD adopted the
#    contributor model.
ENTRY_EXCEPTIONS = {
    "catalog_only_members": ("E3", ["extensions"]),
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
        self.assertEqual(differ, {}, "the two sides disagree about which members are required")

    def test_entry_identifier_is_unconstrained_on_both_sides(self):
        # E1 closed: CatalogEntry types identifier as `text` and the entry schema adds
        # no pattern, so neither side constrains the form. Restoring a constraint to
        # either one fails here.
        _, _, types = self._entry_sides()
        self.assertEqual(types["identifier"][1], "text")
        self.assertIsNone(
            SCHEMA["EntryFields"]["properties"]["identifier"].get("pattern"),
            "the entry schema pins the identifier form again; Appendix C documents it as a convention",
        )
        self.assertTrue(
            SCHEMA["EntryFields"].get("additionalProperties") is True,
            "EntryFields is no longer open, so E3's extras would now be rejected",
        )

    def test_inline_data_is_any_json_value_on_both_sides(self):
        # CatalogEntry types data as `any`, and the entry schema constrained it to an
        # object, so an entry whose type is a text media type and whose data is the text
        # failed the schema and passed the grammar. `application/agent-skills+md` is in
        # the tool's own discovery type list, so that entry is one ARD invites.
        # Restoring "type": "object" to the schema fails here. data sits inside
        # CatalogEntry's group choice, so it is read from the rule text and not from
        # the member map _members builds.
        choice = re.search(r"^\s*\(url: text // data: (\w+)\),", AI_CATALOG_CDDL, re.M)
        self.assertIsNotNone(choice, "CatalogEntry no longer carries the url/data group choice")
        self.assertEqual(choice.group(1), "any")
        self.assertIsNone(
            SCHEMA["EntryFields"]["properties"]["data"].get("type"),
            "the entry schema constrains inline data again, so a text artifact cannot be carried inline",
        )

    def test_result_requirements_match_catalog_entry(self):
        # ADR-0014: a result is a CatalogEntry. ard.cddl says so with an unwrap, which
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

    def test_results_are_entries(self):
        # The grammar side of the same decision: a result is `ard-entry`, with no member
        # list of its own to drift from it. Restating one fails here.
        self.assertRegex(CDDL, r"(?m)^result-entry = ard-entry$", "a result is no longer an ard-entry")
        self.assertRegex(CDDL, r"(?m)^\s*~ard-entry$", "search-result-item no longer unwraps ard-entry")

    # ARD's trust envelope is the catalog's: `trustManifests` reaches ard-entry through
    # ~CatalogEntry as [* TrustManifest], and ard.cddl defines none of the six shapes
    # below. So these compare ard-entry.schema.json against the vendored
    # ai-catalog.cddl, and a drift between the schema and the pinned copy fails here.
    # Every one of those maps is closed, which the last test asserts the schema mirrors.
    TRUST_SHAPES = {
        "TrustManifest": ("TrustManifest",),
        "Subject": ("TrustManifest", "properties", "subject"),
        "Signature": ("TrustManifest", "properties", "signature"),
        "TrustSchema": ("TrustManifest", "properties", "trustSchema"),
        "Attestation": ("TrustManifest", "properties", "attestations", "items"),
        "ProvenanceLink": ("TrustManifest", "properties", "provenance", "items"),
    }

    def _at(self, path):
        node = SCHEMA
        for step in path:
            node = node[step]
        return node

    # A group choice written inside one of those rules, which is Subject's
    # `(digest: text, ? url: text // url: text)`, states a requirement JSON Schema
    # has no equivalent of. Its members are folded in as optional on the CDDL side
    # and the choice itself is pinned separately, exactly as CatalogEntry's
    # url-or-data choice is.
    TRUST_GROUP_CHOICES = {"Subject": ["digest", "url"]}

    def _at(self, path):
        node = SCHEMA
        for step in path:
            node = node[step]
        return node

    def test_trust_shapes_match_the_vendored_catalog(self):
        for rule, path in self.TRUST_SHAPES.items():
            with self.subTest(rule=rule):
                cddl = {name: required for name, (required, _) in _members(rule, AI_CATALOG_CDDL, "ai-catalog.cddl").items()}
                if rule in self.TRUST_GROUP_CHOICES:
                    choice = _group_choice(rule, AI_CATALOG_CDDL, "ai-catalog.cddl")
                    self.assertEqual(
                        choice,
                        self.TRUST_GROUP_CHOICES[rule],
                        f"{rule}'s group choice is no longer over those members",
                    )
                    cddl.update({name: False for name in choice})
                self.assert_same(self._schema_with_arrays(self._at(path)), cddl)

    def test_the_subject_requires_a_digest_or_a_url(self):
        # The group choice above is `at least one of digest and url, both allowed`,
        # measured with the reference Ruby tool. JSON Schema states it as an anyOf,
        # which is the only place that requirement lives on the schema side.
        subject = self._at(self.TRUST_SHAPES["Subject"])
        self.assertEqual(
            sorted(sorted(branch["required"]) for branch in subject["anyOf"]),
            [["digest"], ["url"]],
            "the Subject schema no longer requires one of digest and url",
        )
        self.assertNotIn("digest", subject.get("required", []))

    def test_trust_shapes_are_closed_on_both_sides(self):
        for rule, path in self.TRUST_SHAPES.items():
            with self.subTest(rule=rule):
                # A member-level wildcard only: `? extensions: { * text => any }` is a
                # nested map and does not open the manifest itself.
                body = re.search(r"^" + rule + r" = \{(.*?)^\}", AI_CATALOG_CDDL, re.S | re.M).group(1)
                self.assertIsNone(
                    re.search(r"^\s*\* text => any,?\s*$", body, re.M),
                    f"{rule} is no longer a closed map in the vendored copy",
                )
                self.assertIs(
                    self._at(path).get("additionalProperties"),
                    False,
                    f"ard-entry.schema.json leaves {rule} open where the grammar closes it",
                )

    @staticmethod
    def _schema_with_arrays(obj):
        """Members of a JSON Schema object, as {name: required}, dropping nothing."""
        return _schema(obj)


if __name__ == "__main__":
    unittest.main()
