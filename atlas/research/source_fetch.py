"""Capped source fetching for provided links.

This module fetches external URLs as untrusted text. It does not execute, import,
install, follow shell instructions, or recursively crawl.
"""

from __future__ import annotations

import html
import re
import urllib.request
from dataclasses import dataclass
from typing import Dict

from atlas.research.safety import security_grade_for_text
from atlas.security.url_policy import validate_external_url


MAX_FETCH_BYTES = 256 * 1024
TIMEOUT_SECONDS = 15


@dataclass
class FetchedSource:
    url: str
    ok: bool
    status: int | None
    content_type: str
    title: str
    excerpt: str
    bytes_read: int
    security: Dict[str, object]
    error: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "url": self.url,
            "ok": self.ok,
            "status": self.status,
            "content_type": self.content_type,
            "title": self.title,
            "excerpt": self.excerpt,
            "bytes_read": self.bytes_read,
            "security": self.security,
            "error": self.error,
        }


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        policy = validate_external_url(newurl)
        if not policy.ok:
            raise ValueError(f"blocked redirect target: {policy.error}")
        return super().redirect_request(req, fp, code, msg, headers, policy.normalized_url)


def _strip_html(text: str) -> str:
    text = re.sub(r"(?is)<script.*?</script>", " ", text)
    text = re.sub(r"(?is)<style.*?</style>", " ", text)
    title_match = re.search(r"(?is)<title[^>]*>(.*?)</title>", text)
    title = ""
    if title_match:
        title = html.unescape(re.sub(r"\s+", " ", title_match.group(1))).strip()
    body = re.sub(r"(?s)<[^>]+>", " ", text)
    body = html.unescape(re.sub(r"\s+", " ", body)).strip()
    return title, body


def fetch_url(url: str) -> FetchedSource:
    policy = validate_external_url(url)
    if not policy.ok:
        return FetchedSource(
            url=url,
            ok=False,
            status=None,
            content_type="",
            title="",
            excerpt="",
            bytes_read=0,
            security=policy.security(),
            error=policy.error,
        )
    request = urllib.request.Request(
        policy.normalized_url,
        headers={
            "User-Agent": "CapabilityAtlas/0.1 (+local research; untrusted data fetch)",
        },
    )
    try:
        opener = urllib.request.build_opener(_SafeRedirectHandler)
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", None)
            content_type = response.headers.get("content-type", "")
            raw = response.read(MAX_FETCH_BYTES + 1)
    except Exception as exc:
        return FetchedSource(
            url=url,
            ok=False,
            status=None,
            content_type="",
            title="",
            excerpt="",
            bytes_read=0,
            security={"grade": "unknown", "risk_flags": [], "matched_patterns": [], "note": "Fetch failed."},
            error=str(exc),
        )

    truncated = len(raw) > MAX_FETCH_BYTES
    raw = raw[:MAX_FETCH_BYTES]
    text = raw.decode("utf-8", errors="replace")
    if "html" in content_type.lower() or "<html" in text[:500].lower():
        title, cleaned = _strip_html(text)
    else:
        title = ""
        cleaned = re.sub(r"\s+", " ", text).strip()
    if truncated:
        cleaned += " [TRUNCATED]"
    return FetchedSource(
        url=url,
        ok=True,
        status=status,
        content_type=content_type,
        title=title[:200],
        excerpt=cleaned[:4000],
        bytes_read=len(raw),
        security=security_grade_for_text(cleaned),
    )
