"""Page downloads with an on-disk cache.

Every page is stored under the cache directory as ``<host>/<path>``, exactly
as it was received, so the cache can be inspected, copied or deleted by hand.
"""

from __future__ import annotations

import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__

USER_AGENT = f"cbdiff/{__version__} (+https://github.com/aalemoro/central-bank-diff)"

_SEGMENT = re.compile(r"[A-Za-z0-9._~-]+")


class FetchError(Exception):
    """A page could not be obtained."""


def default_cache_dir() -> Path:
    """``$CBDIFF_CACHE_DIR``, else ``$XDG_CACHE_HOME/cbdiff``, else ``~/.cache/cbdiff``."""
    if os.environ.get("CBDIFF_CACHE_DIR"):
        return Path(os.environ["CBDIFF_CACHE_DIR"])
    if os.environ.get("XDG_CACHE_HOME"):
        return Path(os.environ["XDG_CACHE_HOME"]) / "cbdiff"
    return Path.home() / ".cache" / "cbdiff"


class Fetcher:
    """Returns the text of a page, downloading it only when it has to.

    ``offline`` never touches the network and fails on pages that are not
    cached. ``refresh`` ignores cached copies, once per page. Downloads are
    at least ``delay`` seconds apart, and ``report`` is called with the
    address of each one before the pause that precedes it.
    """

    def __init__(
        self,
        cache_dir: str | os.PathLike[str],
        *,
        offline: bool = False,
        refresh: bool = False,
        user_agent: str = USER_AGENT,
        delay: float = 1.0,
        timeout: float = 30.0,
        report: Callable[[str], None] | None = None,
        urlopen=urllib.request.urlopen,
        monotonic=time.monotonic,
        sleep=time.sleep,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.offline = offline
        self.refresh = refresh
        self.user_agent = user_agent
        self.delay = delay
        self.timeout = timeout
        self._report = report
        self._urlopen = urlopen
        self._monotonic = monotonic
        self._sleep = sleep
        self._downloaded: set[str] = set()
        self._last_download: float | None = None

    def get(self, url: str, *, max_age: float | None = None) -> str:
        """Text of ``url``. A cached copy older than ``max_age`` seconds is replaced."""
        path = self.cache_dir / _relative_path(url)
        if path.is_file() and (self.offline or self._is_fresh(url, path, max_age)):
            return _decode(path.read_bytes())
        if self.offline:
            raise FetchError(f"{url} is not in the cache at {self.cache_dir}")

        body = self._download(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        partial.write_bytes(body)
        os.replace(partial, path)
        self._downloaded.add(url)
        return _decode(body)

    def _is_fresh(self, url: str, path: Path, max_age: float | None) -> bool:
        if self.refresh and url not in self._downloaded:
            return False
        return max_age is None or time.time() - path.stat().st_mtime <= max_age

    def _download(self, url: str) -> bytes:
        if self._report is not None:
            self._report(url)
        if self._last_download is not None:
            wait = self._last_download + self.delay - self._monotonic()
            if wait > 0:
                self._sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        try:
            with self._urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            raise FetchError(f"{url}: HTTP {error.code} {error.reason}") from error
        except OSError as error:  # URLError, timeouts, refused connections
            raise FetchError(f"{url}: {getattr(error, 'reason', error)}") from error
        finally:
            self._last_download = self._monotonic()


def _relative_path(url: str) -> Path:
    """Where ``url`` lives inside the cache. Refuses anything but a plain https file address."""
    parts = urlsplit(url)
    segments = [parts.netloc, *parts.path.split("/")[1:]]
    plain = (
        parts.scheme == "https"
        and not parts.query
        and not parts.fragment
        and len(segments) >= 2
        and all(_SEGMENT.fullmatch(segment) and segment not in {".", ".."} for segment in segments)
    )
    if not plain:
        raise ValueError(f"cannot fetch {url}: only plain https file addresses are supported")
    return Path(*segments)


def _decode(body: bytes) -> str:
    # The Federal Reserve serves UTF-8 with a byte-order mark.
    return body.decode("utf-8-sig", errors="replace")
