"""Safe CLI output helpers."""

from __future__ import annotations

import json
import sys
from typing import Any


def safe_print(text: str = "") -> None:
    """Print text without crashing on narrow Windows console encodings."""

    try:
        print(text)
    except UnicodeEncodeError:
        stream = sys.stdout
        encoding = stream.encoding or "utf-8"
        sanitized = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
        stream.write(sanitized + "\n")
        stream.flush()


def print_json(payload: dict[str, Any] | list[Any]) -> None:
    safe_print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False))
