"""Turns Hermes hooks into conversation events."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from typing import Any

from .display import Display
from .inbox import PLATFORM, Inbox
from .interim import Extras, restore_quote
from .render import Wording
from .sessions import Session, Sessions
from .tracker import Conversation, Status, Subagent, ends_with_question
from .turn import TurnLog, statistics

CLARIFY_TOOL = "clarify"
DELEGATE_TOOL = "delegate_task"
COMPLETED = "completed"
INTERRUPTED = "interrupted"


class BetterChat:
    def __init__(
        self,
        wording: Wording,
        current_session_key: Callable[[], str],
        clock: Callable[[], float] = time.monotonic,
        prepare_adapter: Callable[[Any], None] = lambda adapter: None,
        fold_notes: bool = False,
        show_thinking: bool = False,
        show_stats: bool = False,
        min_tool_calls: int = 0,
        min_seconds: int = 0,
    ):
        self._wording = wording
        self._current_session_key = current_session_key
        self._clock = clock
        self._prepare_adapter = prepare_adapter
        self._fold_notes = fold_notes
        self._show_thinking = show_thinking
        self._show_stats = show_stats
        self._min_tool_calls = min_tool_calls
        self._min_seconds = min_seconds
        self._lock = threading.Lock()
        self._inbox = Inbox()
        self._sessions = Sessions(self._new_session)

    def hooks(self) -> dict[str, Callable[..., None]]:
        return {
            "pre_gateway_dispatch": self.on_message_received,
            "post_gateway_admission": self.on_message_admitted,
            "pre_llm_call": self.on_turn_started,
            "post_llm_call": self.on_reply_written,
            "on_session_end": self.on_turn_ended,
            "pre_tool_call": self.on_tool_started,
            "post_tool_call": self.on_tool_ended,
            "post_api_request": self.on_model_called,
            "api_request_error": self.on_model_failed,
            "subagent_start": self.on_subagent_started,
            "subagent_stop": self.on_subagent_stopped,
            "agent_loop_stopped": self.on_stopped,
        }

    def on_message_received(self, event: Any, gateway: Any, **_: Any) -> None:
        # Before the turn starts: Hermes decides then how to show its tool messages.
        if event.source.platform.value == PLATFORM:
            restore_quote(event)
            self._prepare_adapter(gateway._delivery_adapter_for(event.source))
        with self._lock:
            self._inbox.receive(event, gateway)

    def on_message_admitted(self, session_key: str, message_id: str | None, **_: Any) -> None:
        with self._lock:
            self._inbox.admit(session_key, message_id)

    def on_turn_started(self, session_id: str, **_: Any) -> None:
        session_key = self._current_session_key()
        with self._lock:
            if self._sessions.by_subagent(session_id):
                return
            incoming = self._inbox.take(session_key)
            if incoming is None and self._sessions.get(session_key) is None:
                return
            session = self._sessions.open(session_key)
            # A turn with no new message is Hermes handing back subagent results:
            # the reaction stays on the message that asked for them.
            if incoming:
                session.display.follow(*incoming)
            session.agent_session_id = session_id
            session.conversation.turn_started(new_message=incoming is not None)
            session.reply = ""
            session.log = TurnLog(started_at=self._clock())
            session.display.keep_notes()
        session.display.refresh()

    def on_reply_written(self, session_id: str, assistant_response: Any = "", **_: Any) -> None:
        if not isinstance(assistant_response, str):
            return
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session:
                session.conversation.asked_question = ends_with_question(assistant_response)
                session.reply = assistant_response

    def on_turn_ended(
        self, session_id: str, completed: bool = False, interrupted: bool = False, **_: Any
    ) -> None:
        # Hermes fires the same hook for the agent's turn and for each subagent's run.
        with self._lock:
            parent = self._sessions.by_subagent(session_id)
            if parent:
                status = _outcome(completed, interrupted)
                parent.conversation.finish_subagent(session_id, status, self._clock())
        if parent:
            parent.display.refresh()
        else:
            self._end_agent_turn(session_id, completed, interrupted)

    def _end_agent_turn(self, session_id: str, completed: bool, interrupted: bool) -> None:
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session is None:
                return
            session.conversation.turn_ended(completed, interrupted)
        session_key = self._current_session_key()
        # A turn that failed or was stopped keeps its notes, to show how far it got.
        if completed and not interrupted and session.reply:
            session.display.fold_into_reply(session_key, session.reply, self._extras(session))
        session.display.reveal_lists_after_reply(session_key)
        session.display.refresh()

    def on_tool_started(self, tool_name: str, session_id: str = "", **_: Any) -> None:
        if tool_name != CLARIFY_TOOL:
            return
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session is None:
                return
            session.conversation.waiting_for_answer = True
        session.display.refresh()

    def _extras(self, session: Session) -> Extras:
        log = session.log
        seconds = self._clock() - log.started_at
        if not self._is_worth_detailing(log.tool_uses.total(), seconds):
            return Extras(fold_notes=False)
        # A reply that took no tools has nothing to report but its comments.
        if not log.tool_uses:
            return Extras(self._fold_notes)
        thoughts = tuple(log.thoughts) if self._show_thinking else ()
        if not self._show_stats:
            return Extras(self._fold_notes, thoughts)
        stats = statistics(log, seconds, self._wording.stats)
        return Extras(self._fold_notes, thoughts, stats)

    def _is_worth_detailing(self, tool_calls: int, seconds: float) -> bool:
        """Whether the turn reaches either of the configured sizes, or none is configured."""
        sizes = [(tool_calls, self._min_tool_calls), (seconds, self._min_seconds)]
        wanted = [value >= minimum for value, minimum in sizes if minimum]
        return any(wanted) or not wanted

    def on_model_called(
        self,
        session_id: str = "",
        api_duration: float = 0.0,
        assistant_message: Any = None,
        **_: Any,
    ) -> None:
        with self._lock:
            # Subagents call the model under their own session ids, so they are not counted.
            session = self._sessions.by_agent(session_id)
            if session:
                session.log.add_call(api_duration, assistant_message)

    def on_model_failed(self, session_id: str = "", **_: Any) -> None:
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session:
                session.log.api_errors += 1

    def on_tool_ended(
        self,
        tool_name: str,
        session_id: str = "",
        result: Any = None,
        duration_ms: float | None = None,
        status: str = "",
        error_message: str | None = None,
        args: Any = None,
        **_: Any,
    ) -> None:
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session:
                session.log.add_tool(tool_name, duration_ms, status, error_message or "", args)
        if tool_name not in (CLARIFY_TOOL, DELEGATE_TOOL):
            return
        with self._lock:
            session = self._sessions.by_agent(session_id)
            if session is None:
                return
            if tool_name == CLARIFY_TOOL:
                session.conversation.waiting_for_answer = False
            else:
                session.conversation.dispatch_ended(in_background=_ran_in_background(result))
        session.display.refresh()

    def on_subagent_started(
        self,
        child_session_id: str | None,
        parent_session_id: str | None = None,
        child_goal: str = "",
        **_: Any,
    ) -> None:
        with self._lock:
            session = self._sessions.by_agent(parent_session_id)
            if session is None or not child_session_id:
                return
            session.conversation.starting.append(
                Subagent(child_session_id, child_goal, started_at=self._clock())
            )

    def on_subagent_stopped(
        self, child_session_id: str | None, child_status: str | None = None, **_: Any
    ) -> None:
        with self._lock:
            session = self._sessions.by_subagent(child_session_id)
            if session is None:
                return
            status = _outcome(child_status == COMPLETED, child_status == INTERRUPTED)
            session.conversation.finish_subagent(child_session_id, status, self._clock())
        session.display.refresh()

    def on_stopped(self, session_key: str, **_: Any) -> None:
        with self._lock:
            session = self._sessions.get(session_key)
            if session is None:
                return
            session.conversation.stop()
        session.display.refresh()

    def _new_session(self) -> Session:
        conversation = Conversation()
        return Session(conversation, Display(conversation, self._lock, self._wording))


def _outcome(completed: bool, interrupted: bool) -> Status:
    if interrupted:
        return Status.STOPPED
    return Status.DONE if completed else Status.FAILED


def _ran_in_background(result: Any) -> bool:
    try:
        payload = json.loads(result) if isinstance(result, str) else result
        return payload.get("mode") == "background"
    except (ValueError, AttributeError):
        return False
