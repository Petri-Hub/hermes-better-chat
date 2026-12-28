"""A mapping that forgets its oldest entry, so nothing a long-running gateway keeps can grow."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any


def remember(entries: OrderedDict[str, Any], key: str, value: Any, limit: int) -> None:
    entries[key] = value
    entries.move_to_end(key)
    while len(entries) > limit:
        entries.popitem(last=False)
