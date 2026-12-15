#!/usr/bin/env python3

"""The manifest is an application/ai-catalog+json document (§5.1).

`entries` is required, `specVersion` is SHOULD and `host` is optional, and every
other top-level member is transport-defined and reported without failing. Each case runs
the tool over a temporary file, so the JSON Schema path runs too when `jsonschema`
is installed.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CONFORMANCE_TOOL = REPO_ROOT / "conformance" / "bin" / "conformance-test"

ENTRY = {
    "identifier": "urn:air:manifest.test:fixture:mcp",
    "displayName": "Manifest fixture",
    "type": "application/mcp-server-card+json",
    "url": "https://manifest.test/mcp/fixture.json",
    "representativeQueries": ["find the manifest fixture", "locate a test manifest"],
}


def _run(manifest):
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "ai-catalog.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-S", str(CONFORMANCE_TOOL), "manifest", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )


class ManifestDocumentTests(unittest.TestCase):
    def test_spec_version_and_entries_are_enough(self):
        result = _run({"specVersion": "0.9", "entries": [ENTRY]})

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("specVersion", result.stdout.split("Top-level members ignored")[-1])

    def test_entries_alone_is_enough_and_a_missing_spec_version_warns(self):
        result = _run({"entries": [ENTRY]})

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Missing 'specVersion'", result.stdout)
        self.assertIn("SHOULD carry", result.stdout)
        self.assertNotIn("Missing required 'specVersion'", result.stdout)

    def test_a_missing_entries_array_still_fails(self):
        result = _run({"specVersion": "0.9"})

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Missing required 'entries'", result.stdout)

    def test_a_non_string_spec_version_fails(self):
        result = _run({"specVersion": 0.9, "entries": [ENTRY]})

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("'specVersion' must be a string", result.stdout)

    def test_host_is_a_member_of_the_document_not_an_ignored_extra(self):
        result = _run(
            {
                "specVersion": "0.9",
                "host": {"displayName": "Manifest Fixtures"},
                "entries": [ENTRY],
            }
        )

        self.assertEqual(result.returncode, 0, result.stdout)
        ignored = [
            line for line in result.stdout.splitlines() if "Top-level members ignored" in line
        ]
        self.assertEqual(ignored, [], result.stdout)

    def test_an_unrecognized_top_level_member_is_reported_and_passes(self):
        result = _run(
            {"specVersion": "0.9", "entries": [ENTRY], "generatedAt": "2026-12-14T00:00:00Z"}
        )

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Top-level members ignored by ARD", result.stdout)
        self.assertIn("generatedAt", result.stdout)


if __name__ == "__main__":
    unittest.main()
