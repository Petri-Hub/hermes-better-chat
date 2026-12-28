"""Applies to a Discord adapter the changes to Hermes that its profile asked for."""

from __future__ import annotations

import logging
from typing import Any

from .replies import wrap_send
from .settings import Settings
from .tool_progress import QUOTE_FLAG, add_delete_message, wrap_progress_methods

logger = logging.getLogger(__name__)


def prepare_adapter(adapter: Any, settings: Settings) -> None:
    # There is no adapter while Discord is disconnected.
    if adapter is None:
        return
    try:
        from gateway.platforms.base import BasePlatformAdapter

        add_delete_message(adapter, BasePlatformAdapter)
        if settings.quote_tool_progress:
            from gateway.run_turn_progress import GatewayTurnProgressMixin

            if wrap_progress_methods(GatewayTurnProgressMixin):
                setattr(adapter, QUOTE_FLAG, True)
        if settings.has_sections or settings.pretty_footer:
            from gateway.stream_consumer import GatewayStreamConsumer

            state = wrap_send(adapter, GatewayStreamConsumer)
            if state and settings.pretty_footer:
                state.pretty_footer = True
    except Exception:
        logger.warning("better-chat: could not adjust Hermes' messages", exc_info=True)
