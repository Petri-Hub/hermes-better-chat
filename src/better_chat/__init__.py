"""better-chat: show what a Hermes agent is doing, on Discord."""

from __future__ import annotations

from functools import partial
from typing import Any

from .plugin import BetterChat
from .render import WORDINGS
from .tool_progress import prepare_adapter

DEFAULT_LANGUAGE = "en"


def register(ctx: Any) -> None:
    from gateway.session_context import get_session_env

    language = ctx.get_config("language", DEFAULT_LANGUAGE)
    quoted = ctx.get_config("quote_tool_progress", False) is True

    fold_notes = ctx.get_config("fold_interim_messages", False) is True
    show_thinking = ctx.get_config("show_thinking", False) is True
    show_stats = ctx.get_config("show_turn_stats", False) is True
    sections = fold_notes or show_thinking or show_stats
    pretty_footer = ctx.get_config("pretty_footer", False) is True

    plugin = BetterChat(
        wording=WORDINGS.get(language, WORDINGS[DEFAULT_LANGUAGE]),
        current_session_key=lambda: get_session_env("HERMES_SESSION_KEY"),
        prepare_adapter=partial(
            prepare_adapter, quoted=quoted, sections=sections, pretty_footer=pretty_footer
        ),
        fold_notes=fold_notes,
        show_thinking=show_thinking,
        show_stats=show_stats,
        min_tool_calls=_count(ctx.get_config("details_min_tool_calls", 0)),
        min_seconds=_count(ctx.get_config("details_min_seconds", 0)),
    )

    for hook, callback in plugin.hooks().items():
        ctx.register_hook(hook, callback)


def _count(value: Any) -> int:
    return value if isinstance(value, int) and value > 0 else 0
