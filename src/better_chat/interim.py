"""Adds collapsed sections to a reply: what the agent said between tool calls, how it reasoned,
and what the turn did.

Hermes' plugin API never sees those messages, so this changes Hermes while the gateway runs, the
same as `tool_progress`. If anything no longer looks as expected, the messages are left as sent.
"""

from __future__ import annotations

import functools
import logging
from collections import OrderedDict
from contextvars import ContextVar
from typing import Any, NamedTuple

from .footer import render_footer, split_footer
from .render import Phrase, Wording

logger = logging.getLogger(__name__)

# Set on the adapters whose profile asked for folding, and holds their notes by conversation.
NOTES = "_better_chat_notes"
PENDING = "_better_chat_pending"
# Set on the adapters whose profile asked for the restyled footer.
PRETTY_FOOTER = "_better_chat_footer"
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
# The sends made while one note is being delivered.
_sending: ContextVar[list[Note] | None] = ContextVar("better_chat_sending", default=None)


class Extras(NamedTuple):
    """What goes under a reply besides the comments themselves."""

    fold_notes: bool = True
    thoughts: tuple[str, ...] = ()
    stats: str = ""


class Note(NamedTuple):
    channel_id: str
    message_ids: list[str]
    text: str


class Pending(NamedTuple):
    """The sections waiting for the reply of a conversation."""

    reply: str
    wording: Wording
    extras: Extras


def prepare_notes(adapter: Any, consumer: type) -> None:
    """Start remembering the notes sent through `adapter`. Safe to call more than once."""
    if getattr(adapter, NOTES, None) is not None:
        return
    if not wrap_commentary(consumer):
        return
    send = adapter.send

    @functools.wraps(send)
    async def recording_send(chat_id, content, reply_to=None, metadata=None, **kwargs):
        sending = _sending.get()
        # Hermes marks the send that carries the reply.
        if sending is None and (metadata or {}).get("notify") and not kwargs:
            return await _send_reply(adapter, send, str(chat_id), content, reply_to, metadata)
        result = await send(chat_id, content, reply_to=reply_to, metadata=metadata, **kwargs)
        if sending is not None and result.success and result.message_id:
            channel_id = str((metadata or {}).get("thread_id") or chat_id)
            raw = getattr(result, "raw_response", None) or {}
            ids = [str(i) for i in raw.get("message_ids") or [result.message_id]]
            sending.append(Note(channel_id, ids, content))
        return result

    adapter.send = recording_send
    setattr(adapter, NOTES, OrderedDict())
    setattr(adapter, PENDING, OrderedDict())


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
        getattr(adapter, PENDING).pop(str(chat_id), None)


def expect_reply(adapter: Any, chat_id: str, reply: str, wording: Wording, extras: Extras) -> None:
    """Have the next reply of this conversation carry the sections."""
    pending = getattr(adapter, PENDING, None)
    if pending is not None:
        _keep_latest(pending, str(chat_id), Pending(reply, wording, extras))


async def post_leftover(adapter: Any, chat_id: str) -> None:
    """After the reply: post the sections under it if it could not carry them."""
    pending = getattr(adapter, PENDING, None)
    waiting = pending.pop(str(chat_id), None) if pending is not None else None
    if waiting is None:
        return
    notes = _notes_to_fold(getattr(adapter, NOTES).pop(str(chat_id), []), waiting)
    if not (notes or waiting.extras.thoughts or waiting.extras.stats):
        return
    channel_id = notes[0].channel_id if notes else str(chat_id)
    try:
        section = _sections([_bullet(n.text) for n in notes], MAX_TEXT, waiting)
        await _post(adapter, channel_id, _section_message(section))
    except Exception as error:
        logger.warning("better-chat: could not add the sections, leaving things as sent: %s", error)
        return
    await _delete(adapter, notes)


async def _send_reply(
    adapter: Any,
    send: Any,
    chat_id: str,
    content: str,
    reply_to: str | None,
    metadata: dict,
) -> Any:
    """Send the reply with its sections already in it, so Discord does not mark it as edited."""

    async def plain(text: str, anchor: str | None) -> Any:
        return await send(chat_id, text, reply_to=anchor, metadata=metadata)

    # What goes out when the reply carries no sections.
    styled = _restyle_footer(content) if getattr(adapter, PRETTY_FOOTER, False) else content

    waiting = getattr(adapter, PENDING).get(chat_id)
    if waiting is None:
        return await plain(styled, reply_to)
    chats = getattr(adapter, NOTES)
    notes = _notes_to_fold(chats.get(chat_id, []), waiting)
    if not (notes or waiting.extras.thoughts or waiting.extras.stats):
        return await plain(styled, reply_to)

    # The sections go in the last message of a long reply.
    chunks = adapter._cap_split_chunks(
        adapter.truncate_message(adapter.format_message(content), adapter.MAX_MESSAGE_LENGTH)
    )
    body, footer = split_footer(chunks[-1])
    footer = render_footer(footer) if footer else ""
    room = MAX_TEXT - len(body) - len(footer)
    if room - len(waiting.extras.stats) < MIN_ROOM:
        return await plain(styled, reply_to)

    ids: list[str] = []
    for chunk in chunks[:-1]:
        result = await plain(chunk, None if ids else reply_to)
        if not result.success:
            return result
        ids.append(str(result.message_id))
    anchor = None if ids else reply_to
    channel_id = str(metadata.get("thread_id") or chat_id)
    try:
        section = _sections([_bullet(n.text) for n in notes], room, waiting)
        components = [_text(body), _divider(), section]
        components += [_divider(), _text(footer)] if footer else []
        payload = _reply_message(adapter, components, anchor)
        ids.append(str((await _post(adapter, channel_id, payload))["id"]))
    except Exception as error:
        logger.warning("better-chat: could not put the sections in the reply: %s", error)
        return await plain(_restyle_footer(chunks[-1]), anchor)

    getattr(adapter, PENDING).pop(chat_id, None)
    chats.pop(chat_id, None)
    result = _sent(ids)
    await _record(adapter, channel_id, reply_to, result, content, metadata)
    await _delete(adapter, notes)
    return result


def _restyle_footer(text: str) -> str:
    body, footer = split_footer(text)
    return f"{body}\n\n{render_footer(footer)}" if footer else text


def _sent(ids: list[str]) -> Any:
    from gateway.platforms.base import SendResult

    return SendResult(success=True, message_id=ids[0], raw_response={"message_ids": ids})


async def _record(
    adapter: Any,
    channel_id: str,
    reply_to: str | None,
    result: Any,
    content: str,
    metadata: dict,
) -> None:
    """What Hermes' own send notes down, to know the reply was delivered."""
    try:
        adapter._last_self_message_id[channel_id] = result.raw_response["message_ids"][-1]
        await adapter._record_response_async(reply_to, result, content, True, metadata)
    except Exception:
        logger.warning("better-chat: could not record the reply as sent", exc_info=True)


def _notes_to_fold(sent: list[Note], waiting: Pending) -> list[Note]:
    # Hermes sometimes delivers the reply itself as a note. That one stays in the open.
    reply = waiting.reply.strip()
    return [n for n in sent if waiting.extras.fold_notes and n.text.strip() != reply]


async def _delete(adapter: Any, notes: list[Note]) -> None:
    for note in notes:
        for message_id in note.message_ids:
            await adapter.delete_message(note.channel_id, message_id)


def _sections(texts: list[str], room: int, waiting: Pending) -> dict:
    """One collapsible with what there is to show, cut to fit in `room` characters."""
    wording, extras = waiting.wording, waiting.extras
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
        items.append(_item(wording.notes, shown))
    if thoughts:
        shown = _newest(thoughts, for_thoughts, wording.thoughts_left_out)
        items.append(_item(wording.thoughts, shown))
    if extras.stats:
        items.append(_item(wording.stats.title, extras.stats))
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


async def _post(adapter: Any, channel_id: str, payload: dict) -> dict:
    # discord.py has no collapsible yet, so this calls Discord directly.
    from discord.http import Route

    route = Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id)
    return await adapter._client.http.request(route, json=payload)


def _text(content: str) -> dict:
    return {"type": TEXT_DISPLAY, "content": content}


def _divider() -> dict:
    return {"type": SEPARATOR, "divider": True, "spacing": LARGE_SPACING}


def _item(label: str, text: str) -> dict:
    return {"label": label, "components": [_text(text)]}


def _section_message(section: dict) -> dict:
    return {
        "flags": COMPONENTS_V2 | SILENT,
        "components": [section],
        "allowed_mentions": {"parse": []},
    }


def _reply_message(adapter: Any, components: list[dict], reply_to: str | None) -> dict:
    # A reply pings whom Hermes' own messages may ping.
    mentions = getattr(adapter._client, "allowed_mentions", None)
    payload = {
        "flags": COMPONENTS_V2,
        "components": components,
        "allowed_mentions": mentions.to_dict() if mentions else {"parse": ["users"]},
    }
    if reply_to and adapter._reply_to_mode != "off":
        payload["message_reference"] = {"message_id": str(reply_to), "fail_if_not_exists": False}
    return payload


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


def _keep_latest(pending: OrderedDict[str, Pending], chat_id: str, waiting: Pending) -> None:
    pending[chat_id] = waiting
    pending.move_to_end(chat_id)
    while len(pending) > MAX_CHATS:
        pending.popitem(last=False)


def _remember(chats: OrderedDict[str, list[Note]], chat_id: str, sent: list[Note]) -> None:
    if not sent:
        return
    notes = chats.setdefault(chat_id, [])
    notes.extend(sent)
    del notes[:-MAX_NOTES_PER_CHAT]
    chats.move_to_end(chat_id)
    while len(chats) > MAX_CHATS:
        chats.popitem(last=False)
