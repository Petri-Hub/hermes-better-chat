"""What one turn did, gathered from Hermes' hooks, and how it reads as statistics."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .render import StatsWording

MAX_THOUGHTS = 200
TOP_TOOLS = 6
BAR_WIDTH = 10
FULL_BLOCK, EMPTY_BLOCK = "▰", "▱"


@dataclass
class TurnLog:
    started_at: float = 0.0
    model: str = ""
    calls: int = 0
    api_errors: int = 0
    model_seconds: float = 0.0
    slowest_call: float = 0.0
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    context_tokens: int = 0
    context_length: int = 0
    tool_uses: Counter[str] = field(default_factory=Counter)
    tool_seconds: Counter[str] = field(default_factory=Counter)
    tool_errors: int = 0
    slowest_tool: tuple[float, str] = (0.0, "")
    thoughts: list[str] = field(default_factory=list)

    def add_call(
        self,
        api_duration: float = 0.0,
        usage: dict | None = None,
        context_length: int | None = None,
        model: str = "",
        assistant_message: Any = None,
    ) -> None:
        self.calls += 1
        self.model = model or self.model
        self.model_seconds += api_duration
        self.slowest_call = max(self.slowest_call, api_duration)
        usage = usage or {}
        prompt = usage.get("prompt_tokens") or 0
        self.input_tokens += prompt
        self.cached_tokens += usage.get("cache_read_tokens") or 0
        self.output_tokens += usage.get("output_tokens") or 0
        self.reasoning_tokens += usage.get("reasoning_tokens") or 0
        # The context is as full as the latest request made it.
        self.context_tokens = prompt or self.context_tokens
        self.context_length = context_length or self.context_length
        if thought := _reasoning(assistant_message):
            self.thoughts.append(thought)
            del self.thoughts[:-MAX_THOUGHTS]

    def add_tool(self, name: str, duration_ms: float | None = None, status: str = "") -> None:
        seconds = (duration_ms or 0) / 1000
        self.tool_uses[name] += 1
        self.tool_seconds[name] += seconds
        self.tool_errors += status == "error"
        self.slowest_tool = max(self.slowest_tool, (seconds, name))


def summary(log: TurnLog, seconds: float, wording: StatsWording) -> str:
    """The line shown while the statistics are closed."""
    return wording.summary.format(
        time=_clock(seconds), tools=log.tool_uses.total(), errors=log.tool_errors + log.api_errors
    )


def statistics(log: TurnLog, seconds: float, wording: StatsWording) -> str:
    tools_seconds = sum(log.tool_seconds.values())
    lines = [wording.time, f"- {wording.total}: **{_clock(seconds)}**"]
    lines += [
        f"- {wording.model_time}: {_share(log.model_seconds, seconds)} {_clock(log.model_seconds)}",
        f"- {wording.tool_time}: {_share(tools_seconds, seconds)} {_clock(tools_seconds)}",
        f"- {wording.slowest_call}: {_clock(log.slowest_call)}",
    ]
    if log.context_length:
        used = f"{_tokens(log.context_tokens, wording)} / {_tokens(log.context_length, wording)}"
        lines += [wording.context, f"- {_share(log.context_tokens, log.context_length)} ({used})"]
    if log.input_tokens:
        cached = round(100 * log.cached_tokens / log.input_tokens)
        lines += [
            wording.tokens,
            f"- {wording.input}: {_tokens(log.input_tokens, wording)}",
            f"- {wording.cached}: {cached}%",
            f"- {wording.output}: {_tokens(log.output_tokens, wording)}",
        ]
        if log.reasoning_tokens:
            lines.append(f"- {wording.reasoning}: {_tokens(log.reasoning_tokens, wording)}")
    if log.tool_uses:
        lines.append(wording.tools.format(count=log.tool_uses.total(), errors=log.tool_errors))
        for name, uses in log.tool_uses.most_common(TOP_TOOLS):
            lines.append(f"- `{name}`: {uses}× · {_clock(log.tool_seconds[name])}")
        if (others := len(log.tool_uses) - TOP_TOOLS) > 0:
            lines.append(f"- {wording.others.format(count=others)}")
        slowest, name = log.slowest_tool
        lines.append(f"- {wording.slowest_tool}: `{name}` {_clock(slowest)}")
    lines += [wording.model, f"- `{log.model}`", f"- {wording.calls}: {log.calls}"]
    if log.api_errors:
        lines.append(f"- {wording.api_errors}: {log.api_errors}")
    return "\n".join(lines)


def _reasoning(message: Any) -> str:
    for name in ("reasoning", "reasoning_content"):
        if isinstance(text := getattr(message, name, None), str) and text.strip():
            return text.strip()
    details = getattr(message, "reasoning_details", None) or []
    parts = [d.get("summary") or d.get("text") for d in details if isinstance(d, dict)]
    return "\n".join(part.strip() for part in parts if isinstance(part, str) and part.strip())


def _share(part: float, whole: float) -> str:
    ratio = min(1.0, part / whole) if whole > 0 else 0.0
    full = round(ratio * BAR_WIDTH)
    return f"{FULL_BLOCK * full}{EMPTY_BLOCK * (BAR_WIDTH - full)} {round(ratio * 100)}%"


def _clock(seconds: float) -> str:
    if seconds < 1:
        return "<1s"
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes}m{seconds:02d}s" if minutes else f"{seconds}s"


def _tokens(count: int, wording: StatsWording) -> str:
    for size, suffix in ((1_000_000, "M"), (1_000, "k")):
        if count >= size:
            return f"{count / size:.1f}{suffix}".replace(".0", "").replace(".", wording.decimal)
    return str(count)
