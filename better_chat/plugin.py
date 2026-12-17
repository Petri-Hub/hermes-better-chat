"""Turns Hermes hooks into conversation events."""

from __future__ import annotations

import json
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, NamedTuple

from .display import Display
from .render import Wording
from .tracker import Subagent, ends_with_question

PLATFORM = "discord"
CLARIFY_TOOL = "clarify"
DELEGATE_TOOL = "delegate_task"
COMPLETED = "completed"
# Messages seen but not yet admitted. Unauthorized ones are never admitted, so old ones are dropped.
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


class BetterChat:
    def __init__(
        self,
        wording: Wording,
        current_session_key: Callable[[], str],
        clock: Callable[[], float] = time.monotonic,
    ):
        self._wording = wording
        self._current_session_key = current_session_key
        self._clock = clock
        self._lock = threading.Lock()
        self._seen: OrderedDict[str, Incoming] = OrderedDict()
        self._admitted: dict[str, Incoming] = {}
        self._displays: dict[str, Display] = {}
        self._parents: dict[str, Display] = {}
        self._children: dict[str, Display] = {}

    def hooks(self) -> dict[str, Callable[..., None]]:
        return {
            "pre_gateway_dispatch": self.on_message_received,
            "post_gateway_admission": self.on_message_admitted,
            "pre_llm_call": self.on_turn_started,
            "post_llm_call": self.on_reply_written,
            "on_session_end": self.on_turn_ended,
            "pre_tool_call": self.on_tool_started,
            "post_tool_call": self.on_tool_ended,
            "subagent_start": self.on_subagent_started,
            "subagent_stop": self.on_subagent_stopped,
            "agent_loop_stopped": self.on_stopped,
        }

    def on_message_received(self, event: Any, gateway: Any, **_: Any) -> None:
        source = event.source
        if not event.message_id or source.platform.value != PLATFORM:
            return
        if not hasattr(event.raw_message, "add_reaction"):
            return
        with self._lock:
            self._seen[event.message_id] = Incoming(
                gateway, source, reaction_target(event), event.raw_message
            )
            while len(self._seen) > MAX_REMEMBERED_MESSAGES:
                self._seen.popitem(last=False)

    def on_message_admitted(self, session_key: str, message_id: str | None, **_: Any) -> None:
        with self._lock:
            incoming = self._seen.pop(message_id, None)
            if incoming:
                self._admitted[session_key] = incoming

    def on_turn_started(self, session_id: str, **_: Any) -> None:
        session_key = self._current_session_key()
        with self._lock:
            if session_id in self._children:
                return
            incoming = self._admitted.pop(session_key, None)
            display = self._displays.get(session_key)
            if display is None:
                if incoming is None:
                    return
                display = self._displays[session_key] = Display(self._lock, self._wording)
            # A turn with no new message is Hermes handing back subagent results:
            # the reaction stays on the message that asked for them.
            if incoming:
                display.follow(*incoming)
            self._parents[session_id] = display
            display.conversation.turn_started()
        display.refresh()

    def on_reply_written(self, session_id: str, assistant_response: Any = "", **_: Any) -> None:
        display = self._parents.get(session_id)
        if display is None or not isinstance(assistant_response, str):
            return
        with self._lock:
            display.conversation.asked_question = ends_with_question(assistant_response)

    def on_turn_ended(
        self, session_id: str, completed: bool = False, interrupted: bool = False, **_: Any
    ) -> None:
        # Hermes fires the same hook for the agent's turn and for each subagent's run.
        with self._lock:
            subagent_display = self._children.get(session_id)
            if subagent_display:
                self._finish_subagent(subagent_display, session_id, completed and not interrupted)
        if subagent_display:
            subagent_display.refresh()
        else:
            self._end_agent_turn(session_id, completed, interrupted)

    def _end_agent_turn(self, session_id: str, completed: bool, interrupted: bool) -> None:
        with self._lock:
            display = self._parents.get(session_id)
            if display is None:
                return
            display.conversation.turn_ended(completed, interrupted)
        display.reveal_lists_after_reply(self._current_session_key())
        display.refresh()

    def on_tool_started(self, tool_name: str, session_id: str = "", **_: Any) -> None:
        display = self._parents.get(session_id)
        if display is None or tool_name != CLARIFY_TOOL:
            return
        with self._lock:
            display.conversation.waiting_for_answer = True
        display.refresh()

    def on_tool_ended(
        self, tool_name: str, session_id: str = "", result: Any = None, **_: Any
    ) -> None:
        display = self._parents.get(session_id)
        if display is None or tool_name not in (CLARIFY_TOOL, DELEGATE_TOOL):
            return
        with self._lock:
            if tool_name == CLARIFY_TOOL:
                display.conversation.waiting_for_answer = False
            else:
                display.conversation.dispatch_ended(in_background=_ran_in_background(result))
        display.refresh()

    def on_subagent_started(
        self,
        child_session_id: str | None,
        parent_session_id: str | None = None,
        child_goal: str = "",
        **_: Any,
    ) -> None:
        with self._lock:
            display = self._parents.get(parent_session_id)
            if display is None or not child_session_id:
                return
            self._children[child_session_id] = display
            display.conversation.starting.append(
                Subagent(child_session_id, child_goal, started_at=self._clock())
            )

    def on_subagent_stopped(
        self, child_session_id: str | None, child_status: str | None = None, **_: Any
    ) -> None:
        with self._lock:
            display = self._children.pop(child_session_id, None)
            if display is None:
                return
            self._finish_subagent(display, child_session_id, child_status == COMPLETED)
        display.refresh()

    def on_stopped(self, session_key: str, **_: Any) -> None:
        with self._lock:
            display = self._displays.get(session_key)
            if display is None:
                return
            display.conversation.stop()
        display.refresh()

    def _finish_subagent(self, display: Display, session_id: str, succeeded: bool) -> None:
        subagent = display.conversation.find_subagent(session_id)
        if subagent:
            subagent.finish(succeeded, self._clock())


def _ran_in_background(result: Any) -> bool:
    try:
        payload = json.loads(result) if isinstance(result, str) else result
        return payload.get("mode") == "background"
    except (ValueError, AttributeError):
        return False
