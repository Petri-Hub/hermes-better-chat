"""What the plugin remembers about each Discord adapter: the messages the agent sent between tool
calls, and the sections waiting for a reply.

Hermes' plugin API never sees those messages, so this changes Hermes while the gateway runs, the
same as `tool_progress`. If anything no longer looks as expected, the messages are left as sent.
"""

from __future__ import annotations

import functools
import logging
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from .bounded import remember
from .sections import Extras
from .wording import Wording

logger = logging.getLogger(__name__)

STATE = "_better_chat_state"
WRAPPED = "_better_chat_wrapped"
MAX_CHATS = 256
MAX_NOTES_PER_CHAT = 200


class Note(NamedTuple):
    channel_id: str
    message_ids: list[str]
    text: str


class Pending(NamedTuple):
    """The sections waiting for the reply of a conversation."""

    reply: str
    wording: Wording
    extras: Extras

    def foldable(self, notes: list[Note]) -> list[Note]:
        # Hermes sometimes delivers the reply itself as a note. That one stays in the open.
        reply = self.reply.strip()
        return [n for n in notes if self.extras.fold_notes and n.text.strip() != reply]

    def has_content(self, notes: list[Note]) -> bool:
        return bool(notes or self.extras.thoughts or self.extras.stats)


@dataclass
class AdapterState:
    """Kept on the adapter itself, because each profile has its own."""

    pretty_footer: bool = False
    notes: OrderedDict[str, list[Note]] = field(default_factory=OrderedDict)
    pending: OrderedDict[str, Pending] = field(default_factory=OrderedDict)
    # The notes of the send in progress.
    sending: ContextVar[list[Note] | None] = field(
        default_factory=lambda: ContextVar("better_chat_sending", default=None)
    )


def state_of(adapter: Any) -> AdapterState | None:
    return getattr(adapter, STATE, None)


def forget_notes(adapter: Any, chat_id: str) -> None:
    """Keep the notes of this conversation as they are."""
    if state := state_of(adapter):
        state.notes.pop(str(chat_id), None)
        state.pending.pop(str(chat_id), None)


def expect_reply(adapter: Any, chat_id: str, reply: str, wording: Wording, extras: Extras) -> None:
    """Have the next reply of this conversation carry the sections."""
    if state := state_of(adapter):
        remember(state.pending, str(chat_id), Pending(reply, wording, extras), MAX_CHATS)


def add_note(state: AdapterState, chat_id: str, notes: list[Note]) -> None:
    if not notes:
        return
    kept = [*state.notes.get(chat_id, []), *notes][-MAX_NOTES_PER_CHAT:]
    remember(state.notes, chat_id, kept, MAX_CHATS)


async def delete_notes(adapter: Any, notes: list[Note]) -> None:
    for note in notes:
        for message_id in note.message_ids:
            await adapter.delete_message(note.channel_id, message_id)


def wrap_commentary(consumer: type) -> bool:
    """Make Hermes' stream consumer keep the notes of prepared adapters."""
    deliver = getattr(consumer, "_send_commentary", None)
    if not callable(deliver):
        logger.warning("better-chat: this Hermes sends its notes differently, not folding them")
        return False
    if getattr(consumer, WRAPPED, False):
        return True

    @functools.wraps(deliver)
    async def _send_commentary(self, text):
        state = state_of(self.adapter)
        if state is None:
            return await deliver(self, text)
        sent: list[Note] = []
        token = state.sending.set(sent)
        try:
            return await deliver(self, text)
        finally:
            state.sending.reset(token)
            add_note(state, str(self.chat_id), sent)

    consumer._send_commentary = _send_commentary
    setattr(consumer, WRAPPED, True)
    return True
