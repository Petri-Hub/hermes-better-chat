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

    folded = ctx.get_config("fold_interim_messages", False) is True

    plugin = BetterChat(
        wording=WORDINGS.get(language, WORDINGS[DEFAULT_LANGUAGE]),
        current_session_key=lambda: get_session_env("HERMES_SESSION_KEY"),
        prepare_adapter=partial(prepare_adapter, quoted=quoted, folded=folded),
    )

    for hook, callback in plugin.hooks().items():
        ctx.register_hook(hook, callback)
