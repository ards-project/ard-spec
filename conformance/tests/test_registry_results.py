#!/usr/bin/env python3

"""Registry mode: the entry shape §5.3.2 and §5.3.4 require of each result and item.

The tool's probes are exercised in process, with the registry stubbed. No socket
is opened.
"""

import importlib.machinery
import importlib.util
import io
import json
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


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

ENTRY = {
    "identifier": "urn:air:example.com:weather",
    "displayName": "Weather",
    "type": "application/mcp-server-card+json",
    "url": "https://example.com/mcp/weather.json",
}
RESULT = {**ENTRY, "score": 90, "source": "https://registry.example.com/"}


class _Response(io.BytesIO):
    """The subset of an http.client.HTTPResponse that the probes use."""

    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False


def _without(entry, *terms):
    return {term: value for term, value in entry.items() if term not in terms}


def _probe(results=(), items=None):
    """Run registry mode against a stub; `items` None leaves List unimplemented."""
    bodies = {"/search": {"results": results}}
    if items is not None:
        bodies["/agents"] = {"items": items}

    def opener(request, timeout=None):
        for path, body in bodies.items():
            if request.full_url.endswith(path):
                return _Response(json.dumps(body).encode("utf-8"))
        raise urllib.error.HTTPError(request.full_url, 501, "Not Implemented", None, None)

    tester = TOOL.ConformanceTester()
    with mock.patch.object(TOOL.urllib.request, "urlopen", opener), \
            redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        tester.passed = tester.validate_registry("https://registry.example.com")
    return tester


class RegistryResultTests(unittest.TestCase):
    def assert_one_error(self, tester, *fragments):
        self.assertFalse(tester.passed)
        self.assertEqual(len(tester.errors), 1, tester.errors)
        for fragment in fragments:
            self.assertIn(fragment, tester.errors[0])

    def test_complete_result_and_item_pass(self):
        self.assertEqual(_probe([RESULT], [ENTRY]).errors, [])

    def test_inline_data_satisfies_value_or_reference(self):
        # `data` may be any JSON value, so a falsy one is still present.
        for data in ({"name": "weather"}, {}, "", None):
            with self.subTest(data=data):
                inline = {**_without(ENTRY, "url"), "data": data}
                result = {**_without(RESULT, "url"), "data": data}
                self.assertEqual(_probe([result], [inline]).errors, [])

    def test_missing_identifier_or_type_is_an_error(self):
        for term in ("identifier", "type"):
            with self.subTest(term=term, endpoint="search"):
                self.assert_one_error(
                    _probe([_without(RESULT, term)]), "Result #0", f"'{term}'", "§5.3.2")
            with self.subTest(term=term, endpoint="agents"):
                self.assert_one_error(
                    _probe(items=[_without(ENTRY, term)]), "Item #0", f"'{term}'", "§5.3.4")

    def test_neither_url_nor_data_is_an_error(self):
        self.assert_one_error(_probe([_without(RESULT, "url")]), "neither", "§5.3.2")
        self.assert_one_error(_probe(items=[_without(ENTRY, "url")]), "neither", "§5.3.4")

    def test_both_url_and_data_is_an_error(self):
        self.assert_one_error(_probe([{**RESULT, "data": {}}]), "both", "§5.3.2")
        self.assert_one_error(_probe(items=[{**ENTRY, "data": {}}]), "both", "§5.3.4")

    def test_other_terms_may_be_omitted(self):
        tester = _probe([_without(RESULT, "displayName")], [_without(ENTRY, "displayName")])
        self.assertEqual(tester.errors, [])
        self.assertEqual(tester.warnings, [])

    def test_an_item_needs_no_score_or_source(self):
        self.assertEqual(_probe(items=[ENTRY]).errors, [])

    def test_a_non_object_is_reported_and_the_rest_still_checked(self):
        tester = _probe(["weather", _without(RESULT, "type")])
        self.assertEqual(len(tester.errors), 2, tester.errors)
        self.assertIn("Result #0", tester.errors[0])
        self.assertIn("Result #1", tester.errors[1])

    def test_items_must_be_an_array(self):
        self.assert_one_error(_probe(items={"a": ENTRY}), "'items'", "array")


if __name__ == "__main__":
    unittest.main()
