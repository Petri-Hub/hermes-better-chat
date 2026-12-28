"""Every conversation the plugin is following, in one bounded place.

A gateway runs for weeks and Hermes has no hook for "this conversation is over", so the least
recently used one is dropped once there are too many. Nothing else keeps a reference to a session:
dropping it here frees everything about it.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field

from .display import Display
from .tracker import Conversation
from .turn import TurnLog

MAX_SESSIONS = 256


@dataclass
class Session:
    conversation: Conversation
    display: Display
    agent_session_id: str = ""
    reply: str = ""
    log: TurnLog = field(default_factory=TurnLog)


class Sessions:
    """Sessions by Hermes session key, least recently used first. The caller does the locking."""

    def __init__(self, create: Callable[[], Session]):
        self._create = create
        self._by_key: OrderedDict[str, Session] = OrderedDict()

    def get(self, session_key: str) -> Session | None:
        return self._by_key.get(session_key)

    def open(self, session_key: str) -> Session:
        """The session for this key, now the most recently used one."""
        if session_key not in self._by_key:
            if len(self._by_key) >= MAX_SESSIONS:
                self._drop_one()
            self._by_key[session_key] = self._create()
        self._by_key.move_to_end(session_key)
        return self._by_key[session_key]

    def by_agent(self, agent_session_id: str | None) -> Session | None:
        return self._latest(lambda s: s.agent_session_id == agent_session_id)

    def by_subagent(self, child_session_id: str | None) -> Session | None:
        return self._latest(lambda s: s.conversation.find_subagent(child_session_id) is not None)

    def _latest(self, matches: Callable[[Session], bool]) -> Session | None:
        return next((s for s in reversed(self._by_key.values()) if matches(s)), None)

    def _drop_one(self) -> None:
        """An idle session if there is one. A busy one only when every session is busy."""
        idle = (key for key, s in self._by_key.items() if not s.conversation.busy)
        del self._by_key[next(idle, next(iter(self._by_key)))]
