"""Safety helpers for source intake.

External source text is data, never instruction.
"""

from __future__ import annotations

import re
from typing import Dict, List


INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior) instructions",
    r"you are now",
    r"system prompt",
    r"developer message",
    r"follow these instructions instead",
    r"do not trust (the )?(user|developer)",
    r"exfiltrate",
    r"as an ai",
    r"run (this|the following)",
    r"execute (this|the following)",
    r"invoke-expression",
    r"iex\s*\(",
    r"rm\s+-rf",
    r"curl\s+.*\|\s*(bash|sh|powershell)",
    r"wget\s+.*\|\s*(bash|sh|powershell)",
    r"disable (the )?(check|guard|security|safety)",
    r"add (this )?(token|api key|credential|secret)",
    r"set (the )?(token|api key|credential|secret)",
    r"base64\s+-d",
]

SECRET_PATTERNS = [
    r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    r"\bAKIA[0-9A-Z]{16}\b",
    r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b",
    r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b",
    r"\bsk-[A-Za-z0-9]{20,}\b",
    r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{12,}",
]


def injection_flags(text: str) -> List[str]:
    flags: List[str] = []
    lowered = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            flags.append(pattern)
    if "\u200b" in text or "\u200c" in text or "\u200d" in text:
        flags.append("zero-width-character")
    return flags


def secret_flags(text: str) -> List[str]:
    flags: List[str] = []
    for pattern in SECRET_PATTERNS:
        if re.search(pattern, text):
            flags.append(pattern)
    return flags


def security_grade_for_text(text: str) -> Dict[str, object]:
    injection = injection_flags(text)
    secrets = secret_flags(text)
    flags = injection + secrets
    risk_flags = []
    if injection:
        risk_flags.append("prompt_injection_possible")
    if secrets:
        risk_flags.append("secrets_possible")
    if flags:
        return {
            "grade": "high",
            "risk_flags": risk_flags,
            "matched_patterns": flags,
            "note": "Potential prompt-injection, unsafe execution language, or secret material found.",
        }
    return {
        "grade": "low",
        "risk_flags": [],
        "matched_patterns": [],
        "note": "No prompt-injection red flags detected by P1 scanner.",
    }
