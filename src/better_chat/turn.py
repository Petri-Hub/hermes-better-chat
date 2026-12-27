"""What one turn did, gathered from Hermes' hooks, and how it reads as statistics.

Only what the chat does not already show: the footer has the model, context and duration.
"""

from __future__ import annotations

import difflib
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .render import StatsWording

MAX_THOUGHTS = 200
MAX_TOOLS = 8
MAX_ERRORS = 5
MAX_FILES = 10
MAX_ERROR_LENGTH = 90
MAX_PATH_LENGTH = 48
MAX_NAME_WIDTH = 24
BAR_WIDTH = 10
FULL_BLOCK, EMPTY_BLOCK = "█", "░"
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


def statistics(log: TurnLog, seconds: float, wording: StatsWording) -> str:
    blocks = [_block(wording.time, _times(log, seconds, wording))]
    blocks.append(_block(wording.tools, _tools(log, wording)))
    if log.errors or log.api_errors:
        blocks.append(_block(wording.errors, _errors(log, wording)))
    if log.lines_added or log.lines_removed:
        blocks.append(_block(wording.files, _files(log, wording), "diff"))
    return "\n".join(blocks)


def _block(title: str, lines: list[str], language: str = "") -> str:
    # A fence inside a value would end the block early.
    body = "\n".join(lines).replace("```", "'''")
    return f"**{title}**\n```{language}\n{body}\n```"


def _times(log: TurnLog, seconds: float, wording: StatsWording) -> list[str]:
    rows = [
        (wording.thinking, log.model_seconds),
        (wording.tool_time, sum(log.tool_seconds.values())),
    ]
    width = max(len(label) for label, _ in rows)
    return [f"{label:<{width}}  {_bar(part, seconds)}  {_clock(part)}" for label, part in rows]


def _tools(log: TurnLog, wording: StatsWording) -> list[str]:
    rows = [(_cut(name, MAX_NAME_WIDTH), name) for name, _ in log.tool_uses.most_common(MAX_TOOLS)]
    width = max((len(short) for short, _ in rows), default=0)
    lines = [
        f"{short:<{width}}  {log.tool_uses[name]}×  {_clock(log.tool_seconds[name])}"
        for short, name in rows
    ]
    if (rest := len(log.tool_uses) - MAX_TOOLS) > 0:
        lines.append(wording.others.format(count=rest))
    return lines


def _errors(log: TurnLog, wording: StatsWording) -> list[str]:
    lines = []
    for name, error in log.errors[:MAX_ERRORS]:
        first = str(error or "").strip().split("\n", 1)[0]
        lines.append(f"{name}: {_cut(first, MAX_ERROR_LENGTH)}" if first else name)
    if (rest := len(log.errors) - MAX_ERRORS) > 0:
        lines.append(wording.others.format(count=rest))
    if log.api_errors:
        lines.append(wording.api_errors.format(count=log.api_errors))
    return lines


def _files(log: TurnLog, wording: StatsWording) -> list[str]:
    paths = list(dict.fromkeys([*log.lines_added, *log.lines_removed]))
    lines = []
    for path in paths[:MAX_FILES]:
        short = path if len(path) <= MAX_PATH_LENGTH else "…" + path[-MAX_PATH_LENGTH:]
        added, removed = log.lines_added[path], log.lines_removed[path]
        if added or not removed:
            lines.append(f"+{added:<5}{short}")
        if removed:
            lines.append(f"-{removed:<5}{short}")
    if (rest := len(paths) - MAX_FILES) > 0:
        lines.append(wording.others.format(count=rest))
    return lines


def _reasoning(message: Any) -> str:
    for name in ("reasoning", "reasoning_content"):
        if isinstance(text := getattr(message, name, None), str) and text.strip():
            return text.strip()
    details = getattr(message, "reasoning_details", None) or []
    parts = [d.get("summary") or d.get("text") for d in details if isinstance(d, dict)]
    return "\n".join(part.strip() for part in parts if isinstance(part, str) and part.strip())


def _cut(text: str, length: int) -> str:
    return text if len(text) <= length else text[: length - 1] + "…"


def _bar(part: float, whole: float) -> str:
    ratio = min(1.0, part / whole) if whole > 0 else 0.0
    full = round(ratio * BAR_WIDTH)
    return FULL_BLOCK * full + EMPTY_BLOCK * (BAR_WIDTH - full)


def _clock(seconds: float) -> str:
    if seconds < 1:
        return "<1s"
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes}m{seconds:02d}s" if minutes else f"{seconds}s"
