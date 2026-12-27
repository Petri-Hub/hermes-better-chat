"""Moves what the agent says between tool calls into a collapsed section below its reply.

Hermes' plugin API never sees those messages, so this changes Hermes while the gateway runs, the
same as `tool_progress`. If anything no longer looks as expected, the messages are left as sent.
"""

from __future__ import annotations

import functools
import logging
from collections import OrderedDict
from contextvars import ContextVar
from typing import Any, NamedTuple

from .render import Phrase

logger = logging.getLogger(__name__)

# Set on the adapters whose profile asked for folding, and holds their notes by conversation.
NOTES = "_better_chat_notes"
WRAPPED = "_better_chat_wrapped"
MAX_CHATS = 256
MAX_NOTES_PER_CHAT = 200

# Discord's message flag and component types: https://docs.discord.com/developers/components
COMPONENTS_V2 = 1 << 15
SILENT = 1 << 12
COLLAPSIBLE = 24
TEXT_DISPLAY = 10
MAX_TEXT = 4000

# The sends made while one note is being delivered.
_sending: ContextVar[list[Note] | None] = ContextVar("better_chat_sending", default=None)


class Note(NamedTuple):
    channel_id: str
    message_ids: list[str]
    text: str


def prepare_notes(adapter: Any, consumer: type) -> None:
    """Start remembering the notes sent through `adapter`. Safe to call more than once."""
    if getattr(adapter, NOTES, None) is not None:
        return
    if not wrap_commentary(consumer):
        return
    send = adapter.send

    @functools.wraps(send)
    async def recording_send(*args, **kwargs):
        result = await send(*args, **kwargs)
        sending = _sending.get()
        if sending is not None and result.success and result.message_id:
            chat_id = kwargs.get("chat_id", args[0] if args else "")
            channel_id = (kwargs.get("metadata") or {}).get("thread_id") or chat_id
            text = kwargs.get("content", args[1] if len(args) > 1 else "")
            raw = getattr(result, "raw_response", None) or {}
            ids = raw.get("message_ids") or [result.message_id]
            sending.append(Note(str(channel_id), [str(i) for i in ids], text))
        return result

    adapter.send = recording_send
    setattr(adapter, NOTES, OrderedDict())


def wrap_commentary(consumer: type) -> bool:
    """Make Hermes' stream consumer keep the notes of flagged adapters."""
    deliver = getattr(consumer, "_send_commentary", None)
    if not callable(deliver):
        logger.warning("better-chat: this Hermes sends its notes differently, not folding them")
        return False
    if getattr(consumer, WRAPPED, False):
        return True

    @functools.wraps(deliver)
    async def _send_commentary(self, text):
        chats = getattr(self.adapter, NOTES, None)
        if chats is None:
            return await deliver(self, text)
        sent: list[Note] = []
        token = _sending.set(sent)
        try:
            return await deliver(self, text)
        finally:
            _sending.reset(token)
            _remember(chats, str(self.chat_id), sent)

    consumer._send_commentary = _send_commentary
    setattr(consumer, WRAPPED, True)
    return True


def forget_notes(adapter: Any, chat_id: str) -> None:
    """Keep the notes of this conversation as they are."""
    chats = getattr(adapter, NOTES, None)
    if chats is not None:
        chats.pop(str(chat_id), None)


async def fold_notes(adapter: Any, chat_id: str, reply: str, title: Phrase) -> None:
    """Post the notes as a collapsed section, silently, then delete them where they were."""
    chats = getattr(adapter, NOTES, None)
    if chats is None:
        return
    # Hermes sometimes delivers the reply itself as a note. That one stays in the open.
    notes = [n for n in chats.pop(str(chat_id), []) if n.text.strip() != reply.strip()]
    if not notes:
        return
    channel_id = notes[0].channel_id
    label = title.format(len(notes))
    try:
        for page in _pages([note.text.strip() for note in notes]):
            await _post(adapter, channel_id, _collapsible(label, page))
    except Exception as error:
        logger.warning("better-chat: could not fold the notes, leaving them: %s", error)
        return
    for note in notes:
        for message_id in note.message_ids:
            await adapter.delete_message(channel_id, message_id)


async def _post(adapter: Any, channel_id: str, payload: dict) -> None:
    # discord.py has no collapsible yet, so this calls Discord directly.
    from discord.http import Route

    route = Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id)
    await adapter._client.http.request(route, json=payload)


def _collapsible(label: str, text: str) -> dict:
    item = {"label": label, "components": [{"type": TEXT_DISPLAY, "content": text}]}
    return {
        "flags": COMPONENTS_V2 | SILENT,
        "components": [{"type": COLLAPSIBLE, "items": [item]}],
        "allowed_mentions": {"parse": []},
    }


def _pages(texts: list[str]) -> list[str]:
    """As few pieces of at most `MAX_TEXT` characters as the notes fit in, in order."""
    pages: list[str] = []
    for text in texts:
        for start in range(0, len(text), MAX_TEXT):
            part = text[start : start + MAX_TEXT]
            if pages and len(pages[-1]) + len(part) + 2 <= MAX_TEXT:
                pages[-1] += f"\n\n{part}"
            else:
                pages.append(part)
    return pages


def _remember(chats: OrderedDict[str, list[Note]], chat_id: str, sent: list[Note]) -> None:
    if not sent:
        return
    notes = chats.setdefault(chat_id, [])
    notes.extend(sent)
    del notes[:-MAX_NOTES_PER_CHAT]
    chats.move_to_end(chat_id)
    while len(chats) > MAX_CHATS:
        chats.popitem(last=False)
