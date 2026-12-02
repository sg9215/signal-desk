"""Shared test helpers: repo bootstrap, fixtures path, fake network objects."""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import desk  # noqa: E402  (path bootstrap must come first)

FIXTURES = os.path.join(REPO_ROOT, "examples", "fixtures")

PUBLIC_DNS = [(2, 1, 6, "", ("93.184.216.34", 443))]
PRIVATE_DNS = [(2, 1, 6, "", ("10.0.0.7", 443))]


class FakeResponse:
    """Minimal stand-in for the http.client response object urllib returns."""

    def __init__(self, data=b"{}", status=200, ctype="application/json",
                 encoding=None):
        self.status = status
        self._data = data
        self.headers = {"Content-Type": ctype}
        if encoding:
            self.headers["Content-Encoding"] = encoding

    def getcode(self):
        return self.status

    def read(self, n=-1):
        if n is not None and n >= 0:
            return self._data[:n]
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False
