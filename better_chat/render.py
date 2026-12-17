"""The subagent list, as Discord markdown. `-# ` is Discord's small grey text."""

from __future__ import annotations

from dataclasses import dataclass

from .tracker import Batch, Status, Subagent

SMALL_TEXT = "-# "
MAX_NAME_LENGTH = 60
SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60
ZERO_WIDTH_SPACE = "​"


@dataclass(frozen=True)
class Wording:
    failed: str
    one_finished: str
    many_finished: str


WORDINGS = {
    "en": Wording(
        failed="didn't work",
        one_finished="1 agent finished in {duration}",
        many_finished="{count} agents finished in {duration}",
    ),
    "pt-BR": Wording(
        failed="não deu certo",
        one_finished="1 agente terminou em {duration}",
        many_finished="{count} agentes terminaram em {duration}",
    ),
}


def render_batch(batch: Batch, wording: Wording) -> str:
    # A batch with a failure keeps its lines, so it stays visible which one didn't work.
    if batch.succeeded:
        return SMALL_TEXT + _summary(batch.subagents, wording)
    return "\n".join(SMALL_TEXT + _line(s, wording) for s in batch.subagents)


def short_name(goal: str) -> str:
    """The first line of the goal, without markdown or anything that could ping people."""
    first_line = next((line for line in goal.splitlines() if line.strip()), "")
    name = " ".join(first_line.strip(" #*_`>-").split())
    if len(name) > MAX_NAME_LENGTH:
        name = name[: MAX_NAME_LENGTH - 1].rstrip() + "…"
    return name.replace("@", "@" + ZERO_WIDTH_SPACE)


def format_duration(seconds: float) -> str:
    if seconds < SECONDS_PER_MINUTE:
        return f"{max(1, round(seconds))} s"
    hours, minutes = divmod(round(seconds / SECONDS_PER_MINUTE), MINUTES_PER_HOUR)
    if not hours:
        return f"{minutes} min"
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


def _line(subagent: Subagent, wording: Wording) -> str:
    name = short_name(subagent.goal)
    if subagent.status is Status.WORKING:
        return f"⏳ {name}"
    if subagent.status is Status.FAILED:
        return f"❌ {name} · {wording.failed}"
    return f"✅ {name} · {format_duration(subagent.finished_at - subagent.started_at)}"


def _summary(subagents: list[Subagent], wording: Wording) -> str:
    duration = format_duration(
        max(s.finished_at for s in subagents) - min(s.started_at for s in subagents)
    )
    if len(subagents) == 1:
        return wording.one_finished.format(duration=duration)
    return wording.many_finished.format(count=len(subagents), duration=duration)
