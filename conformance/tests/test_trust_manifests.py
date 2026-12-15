#!/usr/bin/env python3
"""The contributor trust model of §4.5 and its binding rule (§4.5.1)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CONFORMANCE_TOOL = REPO_ROOT / "conformance" / "bin" / "conformance-test"
SCHEMA = json.loads((REPO_ROOT / "spec" / "schemas" / "ard-entry.schema.json").read_text(encoding="utf-8"))
CONTEXT = json.loads((REPO_ROOT / "spec" / "schemas" / "ard.context.jsonld").read_text(encoding="utf-8"))

IDENTIFIER = "urn:air:acme.com:server/weather"


def _entry(**members):
    entry = {
        "identifier": IDENTIFIER,
        "displayName": "Weather",
        "type": "application/mcp-server-card+json",
        "url": "https://api.acme.com/mcp/weather.json",
        "representativeQueries": ["find a weather server", "what is the forecast"],
    }
    entry.update(members)
    return entry


def _run(*entries):
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "ard.json"
        path.write_text(json.dumps({"specVersion": "0.9", "entries": list(entries)}), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-S", str(CONFORMANCE_TOOL), "manifest", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )


class TrustManifestTests(unittest.TestCase):
    def test_a_manifest_without_contributor_is_an_error(self):
        result = _run(_entry(trustManifests=[{"attestations": [{"type": "SOC2-Type2", "uri": "https://acme.com/a.pdf"}]}]))
        self.assertIn("is missing required 'contributor'", result.stdout)
        self.assertNotEqual(result.returncode, 0)

    def test_a_signer_that_differs_from_the_contributor_is_an_error(self):
        manifest = {
            "contributor": "did:web:acme.com",
            "signature": {
                "signer": "did:web:other.example",
                "profile": "https://acme.com/trust/profile",
                "issuedAt": "2026-03-15T10:00:00Z",
                "jws": "eyJhbGciOiJFUzI1NiJ9..",
            },
        }
        result = _run(_entry(trustManifests=[manifest]))
        self.assertIn("MUST be equal", result.stdout)
        self.assertNotEqual(result.returncode, 0)

    def test_the_contributor_denoting_the_publisher_domain_is_the_publisher_manifest(self):
        for contributor in ("did:web:acme.com", "spiffe://acme.com/ns/prod/sa/weather", "https://acme.com/trust"):
            with self.subTest(contributor=contributor):
                result = _run(_entry(trustManifests=[{"contributor": contributor}]))
                self.assertIn(f"Publisher manifest: '{contributor}' denotes 'acme.com'", result.stdout)
                self.assertEqual(result.returncode, 0, result.stdout)

    def test_a_subdomain_or_a_lookalike_does_not_denote_the_publisher(self):
        # §4.5.1 compares whole A-labels, so neither a subdomain nor a suffix match
        # aligns. Each is a third-party manifest: informational, never an error.
        for contributor in (
            "spiffe://prod.acme.com/ns/prod/sa/weather",
            "spiffe://acme.com.evil.example/ns/prod/sa/weather",
            "did:web:dev.acme.com",
        ):
            with self.subTest(contributor=contributor):
                result = _run(_entry(trustManifests=[{"contributor": contributor}]))
                self.assertIn("No publisher manifest", result.stdout)
                self.assertEqual(result.returncode, 0, result.stdout)

    def test_a_third_party_manifest_beside_the_publisher_manifest_is_accepted(self):
        result = _run(
            _entry(
                trustManifests=[
                    {"contributor": "did:web:acme.com"},
                    {"contributor": "did:web:assessor.example", "attestations": [{"type": "SOC2-Type2", "uri": "https://assessor.example/a.pdf"}]},
                ]
            )
        )
        self.assertIn("Publisher manifest: 'did:web:acme.com'", result.stdout)
        self.assertNotIn("No publisher manifest", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_an_identifier_with_no_publisher_component_has_nothing_to_bind(self):
        # The open question §4.5.1 records: the binding reads the URN's publisher
        # component, and an identifier in another form carries none.
        result = _run(
            _entry(identifier="https://acme.com/agents/weather", trustManifests=[{"contributor": "did:web:acme.com"}])
        )
        self.assertIn("carries no publisher component", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_the_singular_member_is_a_warning(self):
        result = _run(_entry(trustManifest={"identity": "did:web:acme.com"}))
        self.assertIn("Carries the singular 'trustManifest'", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_the_schema_and_the_context_name_the_array(self):
        self.assertIn("trustManifests", SCHEMA["$defs"]["EntryFields"]["properties"])
        self.assertEqual(SCHEMA["$defs"]["TrustManifest"]["required"], ["contributor"])
        self.assertIn("trustManifests", CONTEXT["@context"])


if __name__ == "__main__":
    unittest.main()
