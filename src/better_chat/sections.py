"""What goes in the collapsed sections of a reply, cut to fit in one Discord message."""

from __future__ import annotations

from typing import NamedTuple

from .discord_api import collapsible
from .settings import Settings
from .turn import TurnLog
from .turn_stats import statistics
from .wording import Phrase, Wording

# What is left after the statistics goes mostly to the comments, the rest to the reasoning.
THOUGHTS_PERCENT = 20


class Extras(NamedTuple):
    """What a turn's reply may carry besides the agent's comments."""

    fold_notes: bool = True
    thoughts: tuple[str, ...] = ()
    stats: str = ""


def extras_for(log: TurnLog, seconds: float, settings: Settings, wording: Wording) -> Extras:
    if not settings.is_worth_detailing(log.tool_uses.total(), seconds):
        return Extras(fold_notes=False)
    # A reply that took no tools has nothing to report but its comments.
    if not log.tool_uses:
        return Extras(settings.fold_interim_messages)
    return Extras(
        settings.fold_interim_messages,
        tuple(log.thoughts) if settings.show_thinking else (),
        statistics(log, seconds, wording.stats) if settings.show_turn_stats else "",
    )


def build_section(notes: list[str], extras: Extras, wording: Wording, room: int) -> dict:
    """One collapsible with what there is to show, in at most `room` characters."""
    room -= len(extras.stats)
    comments = [_bullet(note) for note in notes]
    thoughts = [_bullet(thought) for thought in extras.thoughts]
    wanted_comments, wanted_thoughts = len("\n".join(comments)), len("\n".join(thoughts))
    # Each side gets its share, and takes what the other does not use.
    for_thoughts = max(room * THOUGHTS_PERCENT // 100, room - wanted_comments - 1)
    for_thoughts = min(for_thoughts, wanted_thoughts)
    for_comments = room - for_thoughts - 1
    items = []
    if wanted_comments:
        items.append((wording.notes, _newest(comments, for_comments, wording.left_out)))
    if thoughts:
        shown = _newest(thoughts, for_thoughts, wording.thoughts_left_out)
        items.append((wording.thoughts, shown))
    if extras.stats:
        items.append((wording.stats.title, extras.stats))
    return collapsible(items)


def _bullet(text: str) -> str:
    return "- " + text.strip().replace("\n", "\n  ")


def _newest(texts: list[str], room: int, left_out: Phrase) -> str:
    """The latest pieces that fit, saying how many earlier ones were left out."""
    if len(whole := "\n".join(texts)) <= room:
        return whole
    for dropped in range(1, len(texts)):
        kept = "\n".join([left_out.format(dropped), *texts[dropped:]])
        if len(kept) <= room:
            return kept
    header = f"{left_out.format(len(texts) - 1)}\n- …" if len(texts) > 1 else "- …"
    tail = max(0, room - len(header))
    return header + texts[-1][len(texts[-1]) - tail :]
