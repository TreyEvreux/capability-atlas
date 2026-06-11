"""Fail-closed object ID validation for file-backed Atlas objects."""

from __future__ import annotations

import re


OBJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


def validate_object_id(object_id: str) -> str:
    normalized = str(object_id or "").strip()
    if not OBJECT_ID_RE.fullmatch(normalized):
        raise ValueError(
            "invalid object id: use 1-128 letters, numbers, underscores, or hyphens; "
            "path separators and dot segments are not allowed"
        )
    return normalized
