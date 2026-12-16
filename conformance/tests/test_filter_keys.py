#!/usr/bin/env python3
"""Filter key checks on §5.3.1 keys and the ARD Filter Path Profile of RFC 9535.

A key beginning with `$` is a path key, a JSONPath query. A key in the profile
is built from the root identifier and child segments only, each carrying exactly
one name or wildcard selector; everything else RFC 9535 defines is outside the
profile, which a registry MAY reject with a 400, so the tool reports it rather
than failing it. A term key and the derived key `publisher` pass unchanged, and
a non-path key carrying a `.` warns, since no dotted path form is defined and
the key is a term name. The tool validates keys; it does not evaluate one
against an entry.
"""

import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CONFORMANCE_TOOL = REPO_ROOT / "conformance" / "bin" / "conformance-test"


def _run(*keys, timeout=10):
    return subprocess.run(
        [sys.executable, "-S", str(CONFORMANCE_TOOL), "filter-key", *keys],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


class FilterKeyTests(unittest.TestCase):
    def assert_passed(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

    def test_trust_manifest_attestation_path_is_in_the_profile(self):
        result = _run("$.trustManifests[*].attestations[*].type")
        self.assert_passed(result)
        self.assertIn("in the ARD Filter Path Profile", result.stdout)

    def test_prefixed_term_as_a_bracketed_name_selector_is_in_the_profile(self):
        result = _run("$['okf:taxonomy'][*]")
        self.assert_passed(result)
        self.assertIn("in the ARD Filter Path Profile", result.stdout)

    def test_wildcard_shorthand_is_in_the_profile(self):
        result = _run("$.trustManifests.*")
        self.assert_passed(result)
        self.assertIn("in the ARD Filter Path Profile", result.stdout)

    def test_publisher_object_path_is_in_the_profile(self):
        """§5.3.1: the Publisher term is constrained with a path key."""
        result = _run("$.publisher.identifier")
        self.assert_passed(result)
        self.assertIn("in the ARD Filter Path Profile", result.stdout)

    def test_bare_term_name_is_a_term_key(self):
        result = _run("type")
        self.assert_passed(result)
        self.assertIn("Term key", result.stdout)

    def test_publisher_is_a_derived_key(self):
        """§5.3.1: `publisher` is computed from the URN, so it has no path form."""
        result = _run("publisher")
        self.assert_passed(result)
        self.assertIn("Derived key", result.stdout)

    def test_dotted_key_warns_and_still_validates(self):
        """§5.3.1: a dotted key is a term name, and the warning says to send a path key."""
        result = _run("trustManifests.attestations.type")
        self.assert_passed(result)
        self.assertIn("Dotted key", result.stdout)
        self.assertIn("no dotted path form", result.stdout)
        self.assertIn("send a path key", result.stdout)
        self.assertNotIn("deprecated", result.stdout)

    def test_a_reverse_dns_term_name_is_read_the_same_way(self):
        """A reverse-DNS term name carries dots and is a term name, not a path."""
        result = _run("com.example.rating")
        self.assert_passed(result)
        self.assertIn("Dotted key", result.stdout)
        self.assertIn("reverse-DNS term name", result.stdout)

    def test_descendant_segment_is_outside_the_profile(self):
        result = _run("$..type")
        self.assert_passed(result)
        self.assertIn("a descendant segment", result.stdout)

    def test_filter_selector_is_outside_the_profile(self):
        result = _run("$.trustManifests[?@.contributor=='did:web:acme.com'].attestations[*].type")
        self.assert_passed(result)
        self.assertIn("a filter selector", result.stdout)

    def test_index_selector_is_outside_the_profile(self):
        """§4.5: the order of `trustManifests` carries no trust or precedence."""
        result = _run("$.trustManifests[0].contributor")
        self.assert_passed(result)
        self.assertIn("an index selector", result.stdout)

    def test_array_slice_selector_is_outside_the_profile(self):
        result = _run("$.trustManifests[0:2].contributor")
        self.assert_passed(result)
        self.assertIn("an array slice selector", result.stdout)

    def test_segment_with_two_selectors_is_outside_the_profile(self):
        result = _run("$['tags','capabilities']")
        self.assert_passed(result)
        self.assertIn("more than one selector", result.stdout)

    def test_bare_root_identifier_is_not_a_filter_key(self):
        result = _run("$")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("at least one segment", result.stdout)

    def test_prefixed_term_as_a_shorthand_is_invalid(self):
        """RFC 9535 Section 2.5.1.1: a member-name-shorthand carries no colon."""
        result = _run("$.okf:taxonomy")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Not a valid filter key", result.stdout)

    def test_unterminated_bracketed_selection_is_invalid(self):
        result = _run("$['tags'")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("unterminated", result.stdout)

    def test_several_keys_are_validated_in_one_run(self):
        result = _run("type", "publisher", "$.trustManifests[*].contributor")
        self.assert_passed(result)
        self.assertIn("Term key", result.stdout)
        self.assertIn("Derived key", result.stdout)
        self.assertIn("in the ARD Filter Path Profile", result.stdout)


if __name__ == "__main__":
    unittest.main()
