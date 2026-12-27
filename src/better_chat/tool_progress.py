"""Changes to Hermes' own "running tool…" messages that its plugin API has no way to make.

Both work by changing Hermes classes while the gateway runs, so check them after an upgrade.
If Hermes no longer looks as expected, they log a warning and leave it alone.
"""

from __future__ import annotations

import functools
import logging
from typing import Any

from .interim import PRETTY_FOOTER, prepare_notes

logger = logging.getLogger(__name__)

# Set on the adapters whose profile asked for quotes. The wrapped methods are shared by every
# profile in the gateway, and each profile has its own adapter.
QUOTE_FLAG = "_better_chat_quote"
WRAPPED = "_better_chat_wrapped"
QUOTED_METHODS = ("_progress_edit_state", "_send_progress_text", "_edit_progress_message")


def quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.split("\n"))


def add_delete_message(adapter: Any, base: type) -> None:
    """Give the Discord adapter `delete_message` when it has none, as in Hermes v0.23.1.

    Hermes needs it for `display.cleanup_progress`, which removes the tool messages after a reply.
    Versions that already have it are left as they are.
    """
    adapter_class = type(adapter)
    if getattr(adapter_class, "delete_message", None) is base.delete_message:
        adapter_class.delete_message = _delete_message


async def _delete_message(self: Any, chat_id: str, message_id: str) -> bool:
    if not self._client:
        return False
    try:
        channel = await self._resolve_channel(chat_id)
        if channel is None:
            return False
        await channel.get_partial_message(int(message_id)).delete()
        return True
    except Exception as error:  # best effort: a missing permission only leaves the message there
        logger.debug("better-chat: could not delete message %s: %s", message_id, error)
        return False


def wrap_progress_methods(mixin: type) -> bool:
    """Make Hermes quote the tool messages of flagged adapters. Safe to call more than once."""
    if not all(callable(getattr(mixin, name, None)) for name in QUOTED_METHODS):
        logger.warning("better-chat: this Hermes sends tool messages differently, not quoting them")
        return False
    if getattr(mixin, WRAPPED, False):
        return True
    edit_state = mixin._progress_edit_state
    send = mixin._send_progress_text
    edit = mixin._edit_progress_message

    @functools.wraps(edit_state)
    def _progress_edit_state(self, adapter):
        state = edit_state(self, adapter)
        if getattr(adapter, QUOTE_FLAG, False):
            # Count the quote marks too, or a long list of tools outgrows one Discord message.
            length = state._progress_len_fn
            state._progress_len_fn = lambda text: length(quote(text))
        return state

    @functools.wraps(send)
    async def _send_progress_text(self, st, text):
        return await send(self, st, quote(text) if getattr(st.adapter, QUOTE_FLAG, False) else text)

    @functools.wraps(edit)
    async def _edit_progress_message(self, st, message_id, content):
        if getattr(st.adapter, QUOTE_FLAG, False):
            content = quote(content)
        return await edit(self, st, message_id, content)

    mixin._progress_edit_state = _progress_edit_state
    mixin._send_progress_text = _send_progress_text
    mixin._edit_progress_message = _edit_progress_message
    setattr(mixin, WRAPPED, True)
    return True


def prepare_adapter(
    adapter: Any, quoted: bool, sections: bool = False, pretty_footer: bool = False
) -> None:
    """Apply the changes a profile asked for to its Discord adapter."""
    # There is no adapter while Discord is disconnected.
    if adapter is None:
        return
    try:
        from gateway.platforms.base import BasePlatformAdapter

        add_delete_message(adapter, BasePlatformAdapter)
        if quoted:
            from gateway.run_turn_progress import GatewayTurnProgressMixin

            if wrap_progress_methods(GatewayTurnProgressMixin):
                setattr(adapter, QUOTE_FLAG, True)
        if pretty_footer:
            setattr(adapter, PRETTY_FOOTER, True)
        if sections or pretty_footer:
            from gateway.stream_consumer import GatewayStreamConsumer

            prepare_notes(adapter, GatewayStreamConsumer)
    except Exception:
        logger.warning("better-chat: could not adjust Hermes' messages", exc_info=True)
