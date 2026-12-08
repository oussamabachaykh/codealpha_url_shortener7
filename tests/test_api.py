import json
import os
import tempfile
import unittest
from pathlib import Path

# isolate data dir before importing app
_tmp = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = _tmp.name
os.environ["BASE_URL"] = "http://localhost:5000"

import app as appmod  # noqa: E402


class URLShortenerTests(unittest.TestCase):
    def setUp(self):
        # fresh store per test
        self.tmp = tempfile.TemporaryDirectory()
        self.store = appmod.URLStore(Path(self.tmp.name) / "urls.json")
        # monkeypatch module store
        self._orig = appmod.store
        appmod.store = self.store

    def tearDown(self):
        appmod.store = self._orig
        self.tmp.cleanup()

    def test_valid_url_accepts_http_https(self):
        self.assertTrue(appmod.is_valid_url("https://example.com/path?q=1"))
        self.assertTrue(appmod.is_valid_url("http://localhost:5000"))
        self.assertTrue(appmod.is_valid_url("http://sub.domain.co.uk/a"))

    def test_invalid_url_rejected(self):
        for bad in ["", "   ", "ftp://example.com", "example.com", "http://", "https:///foo", "javascript:alert(1)", "http://no-dot", "https://exa mple.com"]:
            self.assertFalse(appmod.is_valid_url(bad), bad)

    def test_shorten_creates_unique_code_and_persists(self):
        payload, status = appmod.shorten("https://example.com/one", "localhost:5000")
        self.assertEqual(status, 201)
        self.assertEqual(payload["original_url"], "https://example.com/one")
        self.assertTrue(payload["short_code"])
        self.assertEqual(payload["short_url"], f"http://localhost:5000/{payload['short_code']}")
        # persisted
        rec = self.store.get_by_code(payload["short_code"])
        self.assertIsNotNone(rec)
        self.assertEqual(rec["url"], "https://example.com/one")

    def test_shorten_same_url_returns_same_code(self):
        p1, s1 = appmod.shorten("https://example.com/same", "localhost:5000")
        p2, s2 = appmod.shorten("https://example.com/same", "localhost:5000")
        self.assertEqual(s1, 201)
        self.assertEqual(s2, 200)
        self.assertEqual(p1["short_code"], p2["short_code"])

    def test_resolve_and_hit_increment(self):
        payload, _ = appmod.shorten("https://example.com/hit", "localhost:5000")
        code = payload["short_code"]
        rec = appmod.resolve_code(code)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["url"], "https://example.com/hit")
        self.store.increment_hit(code)
        rec2 = self.store.get_by_code(code)
        self.assertEqual(rec2["hits"], 1)

    def test_resolve_unknown_returns_none(self):
        self.assertIsNone(appmod.resolve_code("nope"))
        self.assertIsNone(appmod.resolve_code("bad!code"))
        self.assertIsNone(appmod.resolve_code(""))

    def test_invalid_shorten_requests(self):
        p, s = appmod.shorten("", "localhost:5000")
        self.assertEqual(s, 400)
        self.assertEqual(p["error"], "missing_url")
        p, s = appmod.shorten("not-a-url", "localhost:5000")
        self.assertEqual(s, 400)
        self.assertEqual(p["error"], "invalid_url")


if __name__ == "__main__":
    unittest.main()
