"""External URL validation for untrusted source fetching."""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field
from typing import List
from urllib.parse import urlparse


MAX_URL_LENGTH = 2048
ALLOWED_SCHEMES = {"http", "https"}
LOCAL_HOSTNAMES = {"localhost", "localhost.localdomain"}


@dataclass
class UrlPolicyResult:
    ok: bool
    normalized_url: str
    risk_flags: List[str] = field(default_factory=list)
    error: str = ""

    def security(self) -> dict[str, object]:
        return {
            "grade": "medium" if not self.ok else "low",
            "risk_flags": self.risk_flags,
            "matched_patterns": [],
            "note": self.error or "URL passed external-fetch policy.",
        }


def _is_forbidden_ip(ip: ipaddress._BaseAddress) -> bool:
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
    )


def validate_external_url(url: str) -> UrlPolicyResult:
    normalized = str(url or "").strip()
    if len(normalized) > MAX_URL_LENGTH:
        return UrlPolicyResult(False, normalized[:MAX_URL_LENGTH], ["url_too_long"], "URL exceeds length limit.")

    parsed = urlparse(normalized)
    if parsed.scheme not in ALLOWED_SCHEMES:
        return UrlPolicyResult(
            False,
            normalized,
            ["unsupported_scheme"],
            "Provided-link fetch supports http/https only. Local files require scoped local-docs ingestion.",
        )
    if not parsed.hostname:
        return UrlPolicyResult(False, normalized, ["missing_hostname"], "URL is missing a hostname.")
    if parsed.username or parsed.password:
        return UrlPolicyResult(False, normalized, ["embedded_credentials"], "URL must not contain embedded credentials.")

    hostname = parsed.hostname.strip().lower()
    if hostname in LOCAL_HOSTNAMES or hostname.endswith(".localhost"):
        return UrlPolicyResult(False, normalized, ["local_hostname"], "Localhost fetches are blocked by default.")

    try:
        literal_ip = ipaddress.ip_address(hostname.strip("[]"))
    except ValueError:
        literal_ip = None
    if literal_ip and _is_forbidden_ip(literal_ip):
        return UrlPolicyResult(False, normalized, ["private_or_local_address"], "Private/local IP fetches are blocked.")

    try:
        infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except OSError as exc:
        return UrlPolicyResult(False, normalized, ["host_resolution_failed"], f"Host resolution failed: {exc}")

    resolved_ips = sorted({item[4][0] for item in infos})
    forbidden = []
    for ip_text in resolved_ips:
        try:
            if _is_forbidden_ip(ipaddress.ip_address(ip_text)):
                forbidden.append(ip_text)
        except ValueError:
            forbidden.append(ip_text)
    if forbidden:
        return UrlPolicyResult(
            False,
            normalized,
            ["private_or_local_address"],
            f"Resolved host includes blocked private/local address: {', '.join(forbidden)}",
        )

    return UrlPolicyResult(True, normalized)
