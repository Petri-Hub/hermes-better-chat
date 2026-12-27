"""Matches an incoming Discord message to the session Hermes admits it into."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any, NamedTuple

PLATFORM = "discord"
# Unauthorized messages are never admitted, and some admitted ones never start a turn,
# so both lists drop their oldest entry when full.
MAX_REMEMBERED_MESSAGES = 256


class Incoming(NamedTuple):
    runner: Any
    source: Any
    message: Any  # what to react to
    fallback: Any  # the message just sent, for when `message` cannot be reacted to


def reaction_target(event: Any) -> Any:
    """The message that opened the thread, because that is the one the channel shows.

    Outside a thread each message gets its own reaction. A thread's id is the id of the message
    it was started from, so that message can be reached from the thread's parent channel.
    """
    message, thread_id = event.raw_message, event.source.thread_id
    if not thread_id or str(message.id) == str(thread_id):
        return message
    parent = getattr(message.channel, "parent", None)
    if not hasattr(parent, "get_partial_message"):
        return message
    return parent.get_partial_message(int(thread_id))


class Inbox:
    """Messages waiting for their turn to start. The caller does the locking."""

    def __init__(self):
        self._seen: OrderedDict[str, Incoming] = OrderedDict()
        self._admitted: OrderedDict[str, Incoming] = OrderedDict()

    def receive(self, event: Any, gateway: Any) -> None:
        source = event.source
        if not event.message_id or source.platform.value != PLATFORM:
            return
        if not hasattr(event.raw_message, "add_reaction"):
            return
        incoming = Incoming(gateway, source, reaction_target(event), event.raw_message)
        _remember(self._seen, event.message_id, incoming)

    def admit(self, session_key: str, message_id: str | None) -> None:
        incoming = self._seen.pop(message_id, None)
        if incoming:
            _remember(self._admitted, session_key, incoming)

    def take(self, session_key: str) -> Incoming | None:
        return self._admitted.pop(session_key, None)


def _remember(messages: OrderedDict[str, Incoming], key: str, incoming: Incoming) -> None:
    messages[key] = incoming
    messages.move_to_end(key)
    while len(messages) > MAX_REMEMBERED_MESSAGES:
        messages.popitem(last=False)
