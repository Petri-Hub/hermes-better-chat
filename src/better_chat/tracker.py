"""What is happening in one conversation, and what that should look like.

Nothing here talks to Hermes or Discord: hooks report events, and the display reads the result.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, StrEnum

QUESTION_MARKS = ("?", "？")
MARKDOWN_AFTER_A_QUESTION = " *_`\"')>"
# A list is forgotten once it is shown. This bounds the ones that never get that far.
MAX_BATCHES = 16


def ends_with_question(reply: str) -> bool:
    last_line = next((line for line in reversed(reply.splitlines()) if line.strip()), "")
    return last_line.rstrip(MARKDOWN_AFTER_A_QUESTION).endswith(QUESTION_MARKS)


class Reaction(StrEnum):
    WORKING = "⏳"
    DONE = "✅"
    FAILED = "❌"
    PAUSED = "⏸️"
    WAITING_FOR_ANSWER = "❓"


class Status(Enum):
    WORKING = "working"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Subagent:
    session_id: str
    goal: str
    started_at: float
    status: Status = Status.WORKING
    finished_at: float | None = None

    def finish(self, succeeded: bool, now: float) -> None:
        self.status = Status.DONE if succeeded else Status.FAILED
        if self.finished_at is None:
            self.finished_at = now


@dataclass
class Batch:
    """Subagents dispatched together. Hermes hands their results back to the agent in one turn."""

    subagents: list[Subagent]
    picked_up: bool = False
    visible: bool = False
    message_id: str | None = None
    posted_text: str | None = None

    @property
    def finished(self) -> bool:
        return all(s.status is not Status.WORKING for s in self.subagents)

    @property
    def succeeded(self) -> bool:
        return all(s.status is Status.DONE for s in self.subagents)


@dataclass
class Conversation:
    turn_running: bool = False
    waiting_for_answer: bool = False
    failed: bool = False
    stopped: bool = False
    asked_question: bool = False
    starting: list[Subagent] = field(default_factory=list)
    batches: list[Batch] = field(default_factory=list)

    @property
    def busy(self) -> bool:
        """Something is still running, or results are waiting to be picked up."""
        return bool(
            self.turn_running or self.starting or any(not b.picked_up for b in self.batches)
        )

    @property
    def reaction(self) -> Reaction:
        if self.stopped:
            return Reaction.PAUSED
        if self.waiting_for_answer:
            return Reaction.WAITING_FOR_ANSWER
        if self.busy:
            return Reaction.WORKING
        if self.asked_question:
            return Reaction.WAITING_FOR_ANSWER
        return Reaction.FAILED if self.failed else Reaction.DONE

    def turn_started(self) -> None:
        self.turn_running = True
        self.failed = False
        self.stopped = False
        self.asked_question = False
        self.starting = []  # left over if `delegate_task` never reported back
        for batch in self.batches:
            if batch.finished:
                batch.picked_up = True

    def turn_ended(self, completed: bool, interrupted: bool) -> None:
        self.turn_running = False
        self.waiting_for_answer = False
        self.failed = not completed and not interrupted

    def stop(self) -> None:
        self.turn_running = False
        self.waiting_for_answer = False
        self.asked_question = False
        self.stopped = True
        self.starting.clear()
        for batch in self.batches:
            batch.picked_up = True

    def dispatch_ended(self, in_background: bool) -> None:
        """Called when `delegate_task` returns. Subagents that ran inside the call are over."""
        if in_background and self.starting:
            self.batches = [*self.batches, Batch(self.starting)][-MAX_BATCHES:]
        self.starting = []

    def find_subagent(self, session_id: str) -> Subagent | None:
        everyone = [*self.starting, *(s for b in self.batches for s in b.subagents)]
        return next((s for s in everyone if s.session_id == session_id), None)
