"""Adds collapsed sections to a reply: what the agent said between tool calls, how it reasoned,
and what the turn did.

Hermes' plugin API never sees those messages, so this changes Hermes while the gateway runs, the
same as `tool_progress`. If anything no longer looks as expected, the messages are left as sent.
"""

from __future__ import annotations

import functools
import logging
import re
from collections import OrderedDict
from contextvars import ContextVar
from typing import Any, NamedTuple

from .render import Phrase, Wording

logger = logging.getLogger(__name__)

# Set on the adapters whose profile asked for folding, and holds their notes by conversation.
NOTES = "_better_chat_notes"
REPLIES = "_better_chat_replies"
WRAPPED = "_better_chat_wrapped"
MAX_CHATS = 256
MAX_NOTES_PER_CHAT = 200

# Discord's message flag and component types: https://docs.discord.com/developers/components
COMPONENTS_V2 = 1 << 15
SILENT = 1 << 12
COLLAPSIBLE = 24
TEXT_DISPLAY = 10
SEPARATOR = 14
LARGE_SPACING = 2
MAX_TEXT = 4000
# Below this there is no room worth opening in the reply.
MIN_ROOM = 500
# What is left after the statistics goes mostly to the comments, the rest to the reasoning.
THOUGHTS_PERCENT = 20
# One part of the line Hermes puts under a reply: how full the context is, or how long it took.
FOOTER_VALUE = re.compile(r"\d+%|<1s|\d+s|\d+m\d\ds")
FOOTER_SEPARATOR = " · "

# The sends made while one note is being delivered.
_sending: ContextVar[list[Note] | None] = ContextVar("better_chat_sending", default=None)


class Extras(NamedTuple):
    """What goes under a reply besides the comments themselves."""

    fold_notes: bool = True
    thoughts: tuple[str, ...] = ()
    stats: str = ""
    stats_summary: str = ""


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
        if result.success and result.message_id:
            chat_id = str(kwargs.get("chat_id", args[0] if args else ""))
            metadata = kwargs.get("metadata") or {}
            channel_id = str(metadata.get("thread_id") or chat_id)
            raw = getattr(result, "raw_response", None) or {}
            ids = [str(i) for i in raw.get("message_ids") or [result.message_id]]
            sending = _sending.get()
            if sending is not None:
                text = kwargs.get("content", args[1] if len(args) > 1 else "")
                sending.append(Note(channel_id, ids, text))
            elif metadata.get("notify"):  # Hermes marks the send that carries the reply.
                _remember_reply(getattr(adapter, REPLIES), chat_id, (channel_id, ids[-1]))
        return result

    adapter.send = recording_send
    setattr(adapter, NOTES, OrderedDict())
    setattr(adapter, REPLIES, OrderedDict())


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
        getattr(adapter, REPLIES).pop(str(chat_id), None)


async def fold(adapter: Any, chat_id: str, reply: str, wording: Wording, extras: Extras) -> None:
    """Put the sections in the reply, or post them under it, and delete the folded comments."""
    chats = getattr(adapter, NOTES, None)
    if chats is None:
        return
    sent_reply = getattr(adapter, REPLIES).pop(str(chat_id), None)
    sent = chats.pop(str(chat_id), [])
    # Hermes sometimes delivers the reply itself as a note. That one stays in the open.
    notes = [n for n in sent if extras.fold_notes and n.text.strip() != reply.strip()]
    if not (notes or extras.thoughts or extras.stats):
        return
    if not (notes or sent_reply):
        return
    texts = [_bullet(note.text) for note in notes]
    try:
        if not (sent_reply and await _join_reply(adapter, *sent_reply, texts, wording, extras)):
            channel_id = notes[0].channel_id if notes else sent_reply[0]
            section = _sections(texts, MAX_TEXT, wording, extras)
            await _post(adapter, channel_id, _section_message(section))
    except Exception as error:
        logger.warning("better-chat: could not add the sections, leaving things as sent: %s", error)
        return
    for note in notes:
        for message_id in note.message_ids:
            await adapter.delete_message(note.channel_id, message_id)


async def _join_reply(
    adapter: Any,
    channel_id: str,
    message_id: str,
    texts: list[str],
    wording: Wording,
    extras: Extras,
) -> bool:
    """Put the sections between the reply's text and its footer. False when it cannot be done."""
    try:
        channel = await adapter._resolve_channel(channel_id)
        message = await channel.get_partial_message(int(message_id)).fetch()
        # A rich message would need its files laid out again.
        if not message.content or message.attachments:
            return False
        body, footer = _split_footer(message.content)
        room = MAX_TEXT - len(body) - len(footer)
        if room - len(extras.stats) < MIN_ROOM:
            return False
        section = _sections(texts, room, wording, extras)
        components = [_text(body), _divider(), section, *([_text(footer)] if footer else [])]
        await _edit(adapter, channel_id, message_id, _reply_message(components))
    except Exception as error:
        logger.warning("better-chat: could not put the sections in the reply: %s", error)
        return False
    return True


def _sections(texts: list[str], room: int, wording: Wording, extras: Extras) -> dict:
    """One collapsible with what there is to show, cut to fit in `room` characters."""
    room -= len(extras.stats)
    thoughts = [_bullet(thought) for thought in extras.thoughts]
    wanted_notes, wanted_thoughts = len("\n".join(texts)), len("\n".join(thoughts))
    # Each side gets its share, and takes what the other does not use.
    for_thoughts = max(room * THOUGHTS_PERCENT // 100, room - wanted_notes - 1)
    for_thoughts = min(for_thoughts, wanted_thoughts)
    for_notes = room - for_thoughts - 1
    items = []
    if texts and wanted_notes:
        shown = _newest(texts, for_notes, wording.left_out)
        items.append(_item(wording.notes.format(len(texts)), shown))
    if thoughts:
        shown = _newest(thoughts, for_thoughts, wording.thoughts_left_out)
        items.append(_item(wording.thoughts.format(len(thoughts)), shown))
    if extras.stats:
        items.append(_item(wording.stats.title, extras.stats, extras.stats_summary))
    return {"type": COLLAPSIBLE, "items": items}


def restore_quote(event: Any) -> None:
    """Hermes quotes a message by its plain text, which a rich message does not have."""
    reference = getattr(event.raw_message, "reference", None)
    quoted = getattr(reference, "resolved", None)
    if quoted is None or getattr(event, "reply_to_text", None) or getattr(quoted, "content", None):
        return
    parts = [getattr(c, "content", None) for c in getattr(quoted, "components", [])]
    text = "\n\n".join(part for part in parts if isinstance(part, str))
    if text:
        event.reply_to_text = text


async def _post(adapter: Any, channel_id: str, payload: dict) -> None:
    # discord.py has no collapsible yet, so this calls Discord directly.
    from discord.http import Route

    route = Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id)
    await adapter._client.http.request(route, json=payload)


async def _edit(adapter: Any, channel_id: str, message_id: str, payload: dict) -> None:
    from discord.http import Route

    route = Route(
        "PATCH",
        "/channels/{channel_id}/messages/{message_id}",
        channel_id=channel_id,
        message_id=message_id,
    )
    await adapter._client.http.request(route, json=payload)


def _text(content: str) -> dict:
    return {"type": TEXT_DISPLAY, "content": content}


def _divider() -> dict:
    return {"type": SEPARATOR, "divider": True, "spacing": LARGE_SPACING}


def _item(label: str, text: str, description: str = "") -> dict:
    item = {"label": label, "components": [_text(text)]}
    return {**item, "description": description} if description else item


def _section_message(section: dict) -> dict:
    return {
        "flags": COMPONENTS_V2 | SILENT,
        "components": [section],
        "allowed_mentions": {"parse": []},
    }


def _reply_message(components: list[dict]) -> dict:
    # Discord refuses the change unless the plain text and link previews are emptied.
    return {
        "content": None,
        "embeds": [],
        "flags": COMPONENTS_V2,
        "components": components,
        "allowed_mentions": {"parse": []},
    }


def _bullet(text: str) -> str:
    return "- " + text.strip().replace("\n", "\n  ")


def _split_footer(content: str) -> tuple[str, str]:
    body, separator, last = content.rstrip().rpartition("\n")
    parts = last.split(FOOTER_SEPARATOR)
    if separator and body.strip() and any(FOOTER_VALUE.fullmatch(part) for part in parts):
        return body.rstrip(), last
    return content, ""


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


def _remember_reply(
    replies: OrderedDict[str, tuple[str, str]], chat_id: str, reply: tuple[str, str]
) -> None:
    replies[chat_id] = reply
    replies.move_to_end(chat_id)
    while len(replies) > MAX_CHATS:
        replies.popitem(last=False)


def _remember(chats: OrderedDict[str, list[Note]], chat_id: str, sent: list[Note]) -> None:
    if not sent:
        return
    notes = chats.setdefault(chat_id, [])
    notes.extend(sent)
    del notes[:-MAX_NOTES_PER_CHAT]
    chats.move_to_end(chat_id)
    while len(chats) > MAX_CHATS:
        chats.popitem(last=False)
