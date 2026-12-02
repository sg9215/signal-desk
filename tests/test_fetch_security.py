"""Adversarial tests: URL validation, fetch hardening, sanitizers, storage."""
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from util import FakeResponse, PRIVATE_DNS, PUBLIC_DNS, desk


class UrlValidationTests(unittest.TestCase):
    def _reject(self, url, reason):
        with self.assertRaises(desk.FetchError) as ctx:
            desk.validate_public_https_url(url, resolve=False)
        self.assertEqual(ctx.exception.reason, reason, url)

    def test_rejects_http_scheme(self):
        self._reject("http://example.com/data", "scheme")

    def test_rejects_file_scheme(self):
        self._reject("file:///etc/passwd", "scheme")

    def test_rejects_ftp_scheme(self):
        self._reject("ftp://example.com/x", "scheme")

    def test_rejects_javascript_scheme(self):
        self._reject("javascript:alert(1)", "scheme")

    def test_rejects_gopher_scheme(self):
        self._reject("gopher://example.com/x", "scheme")

    def test_rejects_missing_scheme(self):
        self._reject("example.com/path", "scheme")

    def test_rejects_ip_literal(self):
        self._reject("https://169.254.169.254/latest/meta-data", "host")

    def test_rejects_private_ip_literal(self):
        self._reject("https://10.0.0.5/x", "host")

    def test_rejects_ipv6_literal(self):
        self._reject("https://[::1]/x", "host")

    def test_rejects_embedded_credentials(self):
        self._reject("https://user:secret@example.com/x", "credentials")

    def test_rejects_non_443_port(self):
        self._reject("https://example.com:8443/x", "port")

    def test_rejects_out_of_range_port_without_crashing(self):
        self._reject("https://example.com:99999/x", "port")
        self._reject("https://example.com:443:443/x", "port")

    def test_rejects_non_ascii_urls(self):
        self._reject("https://example.com/caf\u00e9?q=1", "invalid")

    def test_rejects_localhost(self):
        self._reject("https://localhost/x", "host")

    def test_rejects_local_suffixes(self):
        for host in ("box.local", "db.internal", "nas.lan", "pi.home"):
            self._reject(f"https://{host}/x", "host")

    def test_rejects_whitespace_urls(self):
        self._reject("https://example.com/a b", "invalid")
        self._reject("https://example.com/a\tb", "invalid")

    def test_rejects_control_characters(self):
        self._reject("https://example.com/a\x00b", "invalid")

    def test_rejects_oversized_urls(self):
        self._reject("https://example.com/" + "a" * 3000, "invalid")

    def test_rejects_empty_and_non_strings(self):
        self._reject("", "invalid")
        self._reject(None, "invalid")

    def test_rejects_dns_resolution_failure(self):
        with mock.patch("socket.getaddrinfo",
                        side_effect=socket_error()):
            with self.assertRaises(desk.FetchError):
                desk.validate_public_https_url("https://no-such-host.invalid/x")

    def test_rejects_host_resolving_to_private_range(self):
        with mock.patch("socket.getaddrinfo", return_value=PRIVATE_DNS):
            with self.assertRaises(desk.FetchError) as ctx:
                desk.validate_public_https_url(
                    "https://innocent-looking.example.com/x")
            self.assertEqual(ctx.exception.reason, "private")

    def test_rejects_host_resolving_to_loopback(self):
        loopback = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with mock.patch("socket.getaddrinfo", return_value=loopback):
            with self.assertRaises(desk.FetchError):
                desk.validate_public_https_url("https://loop.example.com/x")

    def test_accepts_public_host(self):
        with mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS):
            desk.validate_public_https_url("https://example.com/x")


def socket_error():
    import socket
    return socket.gaierror("dns failure")


class RedirectHandlerTests(unittest.TestCase):
    def test_redirect_to_http_is_blocked(self):
        handler = desk._ValidatingRedirectHandler()
        with self.assertRaises(desk.FetchError):
            handler.redirect_request(
                None, None, 301, "Moved", {}, "http://evil.example.com/x")

    def test_redirect_to_internal_host_is_blocked(self):
        handler = desk._ValidatingRedirectHandler()
        with self.assertRaises(desk.FetchError):
            handler.redirect_request(
                None, None, 302, "Found", {}, "https://intranet.local/x")

    def test_redirect_hops_are_bounded(self):
        handler = desk._ValidatingRedirectHandler()
        handler.hops = desk.MAX_REDIRECTS
        with self.assertRaises(desk.FetchError):
            handler.redirect_request(
                None, None, 301, "Moved", {}, "https://example.com/x")


class FetchBehaviourTests(unittest.TestCase):
    def _patch_network(self, response=None, side_effect=None):
        dns = mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS)
        opener = mock.patch(
            "urllib.request.OpenerDirector.open",
            return_value=response,
            side_effect=side_effect,
        )
        return dns, opener

    def test_fetch_returns_bytes(self):
        dns, opener = self._patch_network(FakeResponse(b'{"ok": 1}'))
        with dns, opener:
            data = desk.fetch("https://api.example.com/v1", retries=0)
        self.assertEqual(data, b'{"ok": 1}')

    def test_fetch_retries_on_429_then_succeeds(self):
        calls = []

        def flaky(url, timeout=None):
            calls.append(url)
            if len(calls) < 3:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests",
                                             {}, None)
            return FakeResponse(b"{}")

        dns = mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS)
        opener = mock.patch("urllib.request.OpenerDirector.open", side_effect=flaky)
        sleep = mock.patch("time.sleep")
        with dns, opener, sleep:
            data = desk.fetch("https://api.example.com/v1", retries=2)
        self.assertEqual(data, b"{}")
        self.assertEqual(len(calls), 3)

    def test_fetch_does_not_retry_on_404(self):
        calls = []

        def not_found(url, timeout=None):
            calls.append(url)
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

        dns = mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS)
        opener = mock.patch("urllib.request.OpenerDirector.open",
                            side_effect=not_found)
        sleep = mock.patch("time.sleep")
        with dns, opener, sleep:
            with self.assertRaises(desk.FetchError) as ctx:
                desk.fetch("https://api.example.com/missing", retries=2)
        self.assertFalse(ctx.exception.retryable)
        self.assertEqual(len(calls), 1)

    def test_fetch_retries_are_bounded(self):
        calls = []

        def always_500(url, timeout=None):
            calls.append(url)
            raise urllib.error.HTTPError(url, 500, "Server Error", {}, None)

        dns = mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS)
        opener = mock.patch("urllib.request.OpenerDirector.open",
                            side_effect=always_500)
        sleep = mock.patch("time.sleep")
        with dns, opener, sleep:
            with self.assertRaises(desk.FetchError):
                desk.fetch("https://api.example.com/x", retries=2)
        self.assertEqual(len(calls), 3)

    def test_fetch_rejects_oversized_body(self):
        big = b"x" * (desk.DEFAULT_MAX_BYTES + 10)
        dns, opener = self._patch_network(FakeResponse(big))
        with dns, opener:
            with self.assertRaises(desk.FetchError) as ctx:
                desk.fetch("https://api.example.com/big", retries=0)
        self.assertEqual(ctx.exception.reason, "size")

    def test_fetch_rejects_html_content_type(self):
        dns, opener = self._patch_network(FakeResponse(b"<html>", ctype="text/html"))
        with dns, opener:
            with self.assertRaises(desk.FetchError) as ctx:
                desk.fetch("https://example.com/x", retries=0)
        self.assertEqual(ctx.exception.reason, "content-type")

    def test_content_type_error_message_is_terminal_safe(self):
        hostile_ctype = "text/html\x1b]0;pwned\x07"
        dns, opener = self._patch_network(
            FakeResponse(b"<html>", ctype=hostile_ctype))
        with dns, opener:
            with self.assertRaises(desk.FetchError) as ctx:
                desk.fetch("https://example.com/x", retries=0)
        self.assertNotIn("\x1b", str(ctx.exception))

    def test_fetch_rejects_missing_content_type(self):
        dns, opener = self._patch_network(FakeResponse(b"{}", ctype=""))
        with dns, opener:
            with self.assertRaises(desk.FetchError):
                desk.fetch("https://example.com/x", retries=0)

    def test_fetch_decompresses_gzip(self):
        import gzip as gzip_mod
        payload = gzip_mod.compress(b'{"greeting": "hello"}')
        dns, opener = self._patch_network(
            FakeResponse(payload, ctype="application/json", encoding="gzip"))
        with dns, opener:
            data = desk.fetch("https://api.example.com/x", retries=0)
        self.assertEqual(json.loads(data), {"greeting": "hello"})

    def test_fetch_blocks_gzip_bombs(self):
        import gzip as gzip_mod
        bomb = gzip_mod.compress(b"A" * (desk.DEFAULT_MAX_BYTES * 3))
        dns, opener = self._patch_network(
            FakeResponse(bomb, ctype="application/json", encoding="gzip"))
        with dns, opener:
            with self.assertRaises(desk.FetchError) as ctx:
                desk.fetch("https://api.example.com/x", retries=0)
        self.assertEqual(ctx.exception.reason, "size")

    def test_fetch_sends_identity_encoding_and_descriptive_ua(self):
        captured = {}

        class FakeRequest:
            def __init__(self, url, data=None, headers=None, method=None,
                         **kwargs):
                captured.update(headers or {})

        dns = mock.patch("socket.getaddrinfo", return_value=PUBLIC_DNS)
        req = mock.patch("urllib.request.Request", FakeRequest)
        opener = mock.patch("urllib.request.OpenerDirector.open",
                            return_value=FakeResponse(b"{}"))
        with dns, req, opener:
            desk.fetch("https://api.example.com/x", retries=0)
        self.assertIn("identity", captured.get("Accept-Encoding", ""))
        self.assertIn("signal-desk", captured.get("User-Agent", ""))


class SanitizerTests(unittest.TestCase):
    def test_sanitize_replaces_control_characters_with_spaces(self):
        self.assertEqual(desk.sanitize_text("a\x00b\x1fc"), "a b c")

    def test_sanitize_collapses_whitespace(self):
        self.assertEqual(desk.sanitize_text("a   b\t\tc"), "a b c")

    def test_sanitize_truncates_with_ellipsis(self):
        out = desk.sanitize_text("x" * 400, max_len=50)
        self.assertEqual(len(out), 50)
        self.assertTrue(out.endswith("\u2026"))

    def test_sanitize_non_string_returns_empty(self):
        self.assertEqual(desk.sanitize_text(None), "")
        self.assertEqual(desk.sanitize_text(12345), "")

    def test_md_text_escapes_markdown_and_html(self):
        hostile = "a | b `c` [d](e) <f> \\g"
        out = desk.md_text(hostile)
        self.assertNotIn("| b", out.replace("\\|", ""))
        self.assertNotIn("[d]", out)
        self.assertNotIn("<f>", out)
        self.assertNotIn("`c`", out)
        self.assertIn("&lt;f&gt;", out)

    def test_md_text_escapes_emphasis_markers(self):
        out = desk.md_text("**bold** _em_ ~~strike~~")
        self.assertNotIn("**bold**", out)
        self.assertNotIn("_em_", out)
        self.assertNotIn("~~strike~~", out)

    def test_md_link_rejects_unsafe_urls(self):
        out = desk.md_link("javascript:alert(1)", "click")
        self.assertIn("unverified link withheld", out)
        self.assertNotIn("javascript", out)

    def test_md_link_encodes_parens(self):
        out = desk.md_link("https://example.com/a(1)", "x")
        self.assertIn("%281%29", out)

    def test_md_link_escapes_trailing_backslash(self):
        out = desk.md_link("https://example.com/trailing\\", "x")
        self.assertIn("%5C", out)
        self.assertNotIn("\\)", out)

    def test_md_link_accepts_https(self):
        out = desk.md_link("https://example.com/page", "label")
        self.assertEqual(out, "[label](https://example.com/page)")

    def test_slugify_blocks_traversal(self):
        for hostile in ("../../etc/passwd", "..", "a/b/c", "...."):
            slug = desk.slugify(hostile)
            self.assertNotIn("/", slug)
            self.assertNotIn("..", slug)

    def test_slugify_fallback_for_empty(self):
        self.assertEqual(desk.slugify("!!!"), "unnamed")
        self.assertEqual(desk.slugify(None), "unnamed")


class RenderableUrlTests(unittest.TestCase):
    def test_rejects_non_https(self):
        for url in ("javascript:alert(1)", "data:text/html,x", "http://x.com/",
                    "ftp://x.com/", "//x.com/", "mailto:a@b.com"):
            self.assertFalse(desk.is_renderable_https_url(url), url)

    def test_rejects_ip_localhost_and_creds(self):
        self.assertFalse(desk.is_renderable_https_url("https://10.0.0.1/x"))
        self.assertFalse(desk.is_renderable_https_url("https://localhost/x"))
        self.assertFalse(desk.is_renderable_https_url(
            "https://user:pw@example.com/x"))

    def test_rejects_whitespace_and_control_chars(self):
        self.assertFalse(desk.is_renderable_https_url("https://x.com/a b"))
        self.assertFalse(desk.is_renderable_https_url("https://x.com/a\x00b"))

    def test_accepts_plain_https(self):
        self.assertTrue(desk.is_renderable_https_url(
            "https://news.example.com/story?id=3&x=1"))


class StorageTests(unittest.TestCase):
    def test_json_roundtrip_and_sorted_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sub", "doc.json")
            desk.atomic_write_json(path, {"b": 2, "a": 1})
            self.assertEqual(desk.read_json(path), {"a": 1, "b": 2})
            text = open(path, encoding="utf-8").read()
            self.assertLess(text.index('"a"'), text.index('"b"'))

    def test_list_snapshots_ignores_non_stamp_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = desk.topic_root(tmp, "t")
            os.makedirs(os.path.join(root, "20260101T000000Z"))
            os.makedirs(os.path.join(root, "not-a-stamp"))
            os.makedirs(os.path.join(root, "..", "escape-attempt"))
            self.assertEqual(desk.list_snapshots(tmp, "t"),
                             ["20260101T000000Z"])

    def test_prune_removes_only_old_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = desk.topic_root(tmp, "t")
            os.makedirs(os.path.join(root, "20200101T000000Z"))
            os.makedirs(os.path.join(root, "29991231T235959Z"))
            removed = desk.prune_snapshots(tmp, "t", keep_days=30)
            self.assertEqual(removed, ["20200101T000000Z"])
            self.assertTrue(os.path.isdir(os.path.join(root, "29991231T235959Z")))
            self.assertFalse(os.path.isdir(os.path.join(root, "20200101T000000Z")))

    def test_latest_snapshot_dir_raises_when_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(desk.DeskError):
                desk.latest_snapshot_dir(tmp, "nothing")

    def test_window_hours_validation(self):
        self.assertEqual(desk.window_hours("daily"), 36)
        self.assertEqual(desk.window_hours("weekly"), 8 * 24)
        with self.assertRaises(desk.DeskError):
            desk.window_hours("yearly")


if __name__ == "__main__":
    unittest.main()
