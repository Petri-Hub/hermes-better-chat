"""What one turn did, gathered from Hermes' hooks."""

from __future__ import annotations

import difflib
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

MAX_THOUGHTS = 200
# The lines of Hermes' multi-file patches that name a file.
PATCH_FILES = ("*** Update File: ", "*** Add File: ", "*** Delete File: ")


@dataclass
class TurnLog:
    started_at: float = 0.0
    model_seconds: float = 0.0
    api_errors: int = 0
    tool_uses: Counter[str] = field(default_factory=Counter)
    tool_seconds: Counter[str] = field(default_factory=Counter)
    errors: list[tuple[str, str]] = field(default_factory=list)
    lines_added: Counter[str] = field(default_factory=Counter)
    lines_removed: Counter[str] = field(default_factory=Counter)
    thoughts: list[str] = field(default_factory=list)

    def add_call(self, api_duration: float = 0.0, assistant_message: Any = None) -> None:
        self.model_seconds += api_duration
        if thought := _reasoning(assistant_message):
            self.thoughts.append(thought)
            del self.thoughts[:-MAX_THOUGHTS]

    def add_tool(
        self,
        name: str,
        duration_ms: float | None = None,
        status: str = "",
        error: str = "",
        args: Any = None,
    ) -> None:
        self.tool_uses[name] += 1
        self.tool_seconds[name] += (duration_ms or 0) / 1000
        if status == "error":
            self.errors.append((name, error))
        elif isinstance(args, dict):
            self._add_changes(name, args)

    def _add_changes(self, tool: str, args: dict) -> None:
        path = args.get("path")
        if tool == "write_file" and path:
            self.lines_added[path] += len(str(args.get("content", "")).splitlines())
        elif tool == "patch" and path:
            old, new = (str(args.get(k, "")).splitlines() for k in ("old_string", "new_string"))
            for line in difflib.ndiff(old, new):
                self.lines_added[path] += line.startswith("+ ")
                self.lines_removed[path] += line.startswith("- ")
        elif tool == "patch":
            self._add_patch(str(args.get("patch", "")))

    def _add_patch(self, patch: str) -> None:
        path = ""
        for line in patch.splitlines():
            if line.startswith(PATCH_FILES):
                path = line.split(": ", 1)[1].strip()
                self.lines_added[path] += 0
            elif path and line.startswith("+"):
                self.lines_added[path] += 1
            elif path and line.startswith("-"):
                self.lines_removed[path] += 1


def _reasoning(message: Any) -> str:
    for name in ("reasoning", "reasoning_content"):
        if isinstance(text := getattr(message, name, None), str) and text.strip():
            return text.strip()
    details = getattr(message, "reasoning_details", None) or []
    parts = [d.get("summary") or d.get("text") for d in details if isinstance(d, dict)]
    return "\n".join(part.strip() for part in parts if isinstance(part, str) and part.strip())
