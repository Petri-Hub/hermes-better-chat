"""Sends a reply with its sections already in it, so Discord does not mark it as edited."""

from __future__ import annotations

import functools
import logging
from typing import Any

from . import discord_api
from .footer import render_footer, restyle_footer, split_footer
from .notes import STATE, AdapterState, Note, delete_notes, state_of, wrap_commentary
from .sections import build_section

logger = logging.getLogger(__name__)

# Below this there is no room worth opening in the reply.
MIN_ROOM = 500


def wrap_send(adapter: Any, consumer: type) -> AdapterState | None:
    """Start following what `adapter` sends. Safe to call more than once."""
    if state := state_of(adapter):
        return state
    if not wrap_commentary(consumer):
        return None
    state = AdapterState()
    send = adapter.send

    @functools.wraps(send)
    async def recording_send(chat_id, content, reply_to=None, metadata=None, **kwargs):
        sending = state.sending.get()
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
    setattr(adapter, STATE, state)
    return state


async def post_leftover(adapter: Any, chat_id: str) -> None:
    """After the reply: post the sections under it if it could not carry them."""
    state = state_of(adapter)
    waiting = state.pending.pop(str(chat_id), None) if state else None
    if waiting is None:
        return
    notes = waiting.foldable(state.notes.pop(str(chat_id), []))
    if not waiting.has_content(notes):
        return
    channel_id = notes[0].channel_id if notes else str(chat_id)
    try:
        texts = [note.text for note in notes]
        section = build_section(texts, waiting.extras, waiting.wording, discord_api.MAX_TEXT)
        await discord_api.post_message(adapter, channel_id, discord_api.silent_message([section]))
    except Exception as error:
        logger.warning("better-chat: could not add the sections, leaving things as sent: %s", error)
        return
    await delete_notes(adapter, notes)


async def _send_reply(
    adapter: Any,
    send: Any,
    chat_id: str,
    content: str,
    reply_to: str | None,
    metadata: dict,
) -> Any:
    state = state_of(adapter)

    async def plain(text: str, anchor: str | None) -> Any:
        return await send(chat_id, text, reply_to=anchor, metadata=metadata)

    async def without_sections() -> Any:
        styled = restyle_footer(content) if state.pretty_footer else content
        return await plain(styled, reply_to)

    waiting = state.pending.get(chat_id)
    if waiting is None:
        return await without_sections()
    notes = waiting.foldable(state.notes.get(chat_id, []))
    if not waiting.has_content(notes):
        return await without_sections()

    # The sections go in the last message of a long reply.
    chunks = adapter.truncate_message(adapter.format_message(content), adapter.MAX_MESSAGE_LENGTH)
    # Only Hermes v0.23 caps a very long reply here. Since v1 it becomes a file before `send`.
    cap = getattr(adapter, "_cap_split_chunks", None)
    if cap is not None:
        chunks = cap(chunks)
    body, footer = split_footer(chunks[-1])
    footer = render_footer(footer) if footer else ""
    room = discord_api.MAX_TEXT - len(body) - len(footer)
    if room - len(waiting.extras.stats) < MIN_ROOM:
        return await without_sections()

    ids: list[str] = []
    for chunk in chunks[:-1]:
        result = await plain(chunk, None if ids else reply_to)
        if not result.success:
            return result
        ids.append(str(result.message_id))
    anchor = None if ids else reply_to
    channel_id = str(metadata.get("thread_id") or chat_id)
    try:
        texts = [note.text for note in notes]
        section = build_section(texts, waiting.extras, waiting.wording, room)
        components = [discord_api.text_display(body), discord_api.divider(), section]
        if footer:
            components += [discord_api.divider(), discord_api.text_display(footer)]
        payload = discord_api.reply_message(adapter, components, anchor)
        message = await discord_api.post_message(adapter, channel_id, payload)
        ids.append(str(message["id"]))
    except Exception as error:
        logger.warning("better-chat: could not put the sections in the reply: %s", error)
        return await plain(restyle_footer(chunks[-1]), anchor)

    state.pending.pop(chat_id, None)
    state.notes.pop(chat_id, None)
    result = _sent(ids)
    await _record(adapter, channel_id, reply_to, result, content, metadata)
    await delete_notes(adapter, notes)
    return result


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
