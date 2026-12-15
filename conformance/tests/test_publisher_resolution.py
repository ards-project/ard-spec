#!/usr/bin/env python3

"""Publisher resolution mode: the §5.1 two-path resolution and what each outcome reports.

The tool's resolver is exercised in process, with the two well-known fetches
stubbed. No socket is opened and no name is resolved.
"""

import importlib.machinery
import importlib.util
import io
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CONFORMANCE_TOOL = REPO_ROOT / "conformance" / "bin" / "conformance-test"


def _load_tool():
    loader = importlib.machinery.SourceFileLoader(
        "ard_conformance_tool", str(CONFORMANCE_TOOL)
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


TOOL = _load_tool()

MANIFEST = '{"specVersion": "0.9", "entries": []}'
ALIAS_MANIFEST = '{"specVersion": "0.9", "entries": [], "host": {"displayName": "Alias"}}'


class _Response(io.BytesIO):
    """The subset of an http.client.HTTPResponse that fetch() uses."""

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False


def _urlopen(bodies):
    """A urlopen that serves `bodies` by URL and 404s every other URL."""

    def opener(url, timeout=None):
        for suffix, body in bodies.items():
            if url.endswith(suffix):
                return _Response(body.encode("utf-8"))
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)

    return opener


class PublisherResolutionTests(unittest.TestCase):
    def setUp(self):
        self.tester = TOOL.ConformanceTester()
        self._urlopen = TOOL.urllib.request.urlopen
        self.addCleanup(setattr, TOOL.urllib.request, "urlopen", self._urlopen)

    def resolve(self, bodies, domain="publisher.test"):
        TOOL.urllib.request.urlopen = _urlopen(bodies)
        output = io.StringIO()
        with redirect_stdout(output):
            content, url = self.tester.resolve_publisher(domain)
        return content, url, output.getvalue()

    def test_ai_catalog_json_resolves_and_reports_nothing(self):
        content, url, stdout = self.resolve({"/.well-known/ai-catalog.json": MANIFEST})

        self.assertEqual(content, MANIFEST)
        self.assertEqual(url, "https://publisher.test/.well-known/ai-catalog.json")
        self.assertEqual(self.tester.errors, [])
        self.assertEqual(self.tester.warnings, [])
        self.assertEqual(self.tester.infos, [])
        self.assertIn("a path consumers are required to fetch", stdout)

    def test_ard_json_alone_resolves_and_reports_nothing(self):
        content, url, stdout = self.resolve({"/.well-known/ard.json": ALIAS_MANIFEST})

        self.assertEqual(content, ALIAS_MANIFEST)
        self.assertEqual(url, "https://publisher.test/.well-known/ard.json")
        self.assertEqual(self.tester.errors, [])
        self.assertEqual(self.tester.warnings, [])
        self.assertEqual(self.tester.infos, [])
        self.assertIn("a path consumers are required to fetch", stdout)

    def test_both_paths_are_fetched_even_when_the_first_resolves(self):
        _, _, stdout = self.resolve(
            {
                "/.well-known/ai-catalog.json": MANIFEST,
                "/.well-known/ard.json": MANIFEST,
            }
        )

        self.assertIn("https://publisher.test/.well-known/ai-catalog.json", stdout)
        self.assertIn("https://publisher.test/.well-known/ard.json", stdout)
        self.assertEqual(self.tester.warnings, [])

    def test_two_different_bodies_at_the_two_paths_is_a_warning(self):
        content, url, _ = self.resolve(
            {
                "/.well-known/ai-catalog.json": MANIFEST,
                "/.well-known/ard.json": ALIAS_MANIFEST,
            }
        )

        self.assertEqual(content, MANIFEST)
        self.assertEqual(url, "https://publisher.test/.well-known/ai-catalog.json")
        self.assertEqual(self.tester.errors, [])
        self.assertEqual(len(self.tester.warnings), 1)
        self.assertIn("different bodies", self.tester.warnings[0])
        self.assertIn("§4.6", self.tester.warnings[0])

    def test_neither_path_is_an_error_naming_the_other_mechanisms(self):
        content, url, _ = self.resolve({})

        self.assertIsNone(content)
        self.assertIsNone(url)
        self.assertEqual(len(self.tester.errors), 1)
        self.assertIn("/.well-known/ai-catalog.json", self.tester.errors[0])
        self.assertIn("/.well-known/ard.json", self.tester.errors[0])
        self.assertIn("link relation", self.tester.errors[0])

    def test_one_document_at_both_paths_resolves_ai_catalog_json(self):
        content, url, _ = self.resolve(
            {
                "/.well-known/ai-catalog.json": MANIFEST,
                "/.well-known/ard.json": MANIFEST,
            }
        )

        self.assertEqual(content, MANIFEST)
        self.assertEqual(url, "https://publisher.test/.well-known/ai-catalog.json")
        self.assertEqual(self.tester.warnings, [])

    def test_a_bare_domain_is_resolved_over_https(self):
        _, url, _ = self.resolve(
            {"/.well-known/ai-catalog.json": MANIFEST}, "publisher.test/"
        )

        self.assertEqual(url, "https://publisher.test/.well-known/ai-catalog.json")

    def test_an_explicit_http_origin_is_kept(self):
        _, url, _ = self.resolve(
            {"/.well-known/ai-catalog.json": MANIFEST}, "http://publisher.test"
        )

        self.assertEqual(url, "http://publisher.test/.well-known/ai-catalog.json")


if __name__ == "__main__":
    unittest.main()
