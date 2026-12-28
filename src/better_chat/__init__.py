"""better-chat: show what a Hermes agent is doing, on Discord."""

from __future__ import annotations

from functools import partial
from typing import Any

from .adapter import prepare_adapter
from .plugin import BetterChat
from .settings import DEFAULT_LANGUAGE, Settings
from .wording import WORDINGS


def register(ctx: Any) -> None:
    from gateway.session_context import get_session_env

    settings = Settings.read(ctx.get_config)
    plugin = BetterChat(
        wording=WORDINGS.get(settings.language, WORDINGS[DEFAULT_LANGUAGE]),
        current_session_key=lambda: get_session_env("HERMES_SESSION_KEY"),
        prepare_adapter=partial(prepare_adapter, settings=settings),
        settings=settings,
    )

    for hook, callback in plugin.hooks().items():
        ctx.register_hook(hook, callback)
