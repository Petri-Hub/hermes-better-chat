"""better-chat: show what a Hermes agent is doing, on Discord."""

from __future__ import annotations

from typing import Any

from .plugin import BetterChat
from .render import WORDINGS

DEFAULT_LANGUAGE = "en"


def register(ctx: Any) -> None:
    from gateway.session_context import get_session_env

    language = ctx.get_config("language", DEFAULT_LANGUAGE)

    plugin = BetterChat(
        wording=WORDINGS.get(language, WORDINGS[DEFAULT_LANGUAGE]),
        current_session_key=lambda: get_session_env("HERMES_SESSION_KEY"),
    )

    for hook, callback in plugin.hooks().items():
        ctx.register_hook(hook, callback)
