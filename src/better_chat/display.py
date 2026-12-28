"""Makes Discord match a conversation: one reaction on the user's message, one message per batch.

Hooks run on many threads and change state whenever they like. `refresh` only asks the gateway's
event loop to compare what is on Discord with what should be, so calling it twice is harmless.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from typing import Any

from .notes import expect_reply, forget_notes
from .replies import post_leftover
from .sections import Extras
from .subagent_list import render_batch
from .tracker import Batch, Conversation, Reaction
from .wording import Wording

logger = logging.getLogger(__name__)


class Display:
    def __init__(self, conversation: Conversation, state_lock: threading.Lock, wording: Wording):
        self._conversation = conversation
        self._state_lock = state_lock
        self._wording = wording
        self._io_lock = asyncio.Lock()
        self._shown: tuple[Any, Reaction] | None = None
        self._runner: Any = None
        self._adapter: Any = None
        self._chat_id = ""
        self._target: Any = None
        self._fallback: Any = None

    def follow(self, runner: Any, source: Any, message: Any, fallback: Any) -> None:
        """React to `message` from now on, and post in its conversation."""
        self._runner = runner
        self._adapter = runner._delivery_adapter_for(source)
        self._chat_id = source.chat_id
        self._target = message
        self._fallback = fallback

    def refresh(self) -> None:
        asyncio.run_coroutine_threadsafe(self._reconcile(), self._runner._gateway_loop)

    def keep_notes(self) -> None:
        forget_notes(self._adapter, self._chat_id)

    def fold_into_reply(self, session_key: str, reply: str, extras: Extras) -> None:
        adapter, chat_id = self._adapter, self._chat_id
        expect_reply(adapter, chat_id, reply, self._wording, extras)

        def post_under_it() -> None:
            coroutine = post_leftover(adapter, chat_id)
            asyncio.run_coroutine_threadsafe(coroutine, self._runner._gateway_loop)

        self._after_reply(session_key, post_under_it)

    def reveal_lists_after_reply(self, session_key: str) -> None:
        """Post new lists once Hermes has sent the reply, so they appear under it."""
        if all(batch.visible for batch in self._conversation.batches):
            return
        if not self._after_reply(session_key, self._reveal_lists):
            logger.warning("better-chat: could not wait for the reply, posting the list now")
            self._reveal_lists()

    def _after_reply(self, session_key: str, callback: Callable[[], None]) -> bool:
        try:
            self._adapter.register_post_delivery_callback(
                session_key,
                callback,
                generation=self._runner._current_session_run_generation(session_key),
            )
        except Exception:
            return False
        return True

    def _reveal_lists(self) -> None:
        with self._state_lock:
            for batch in self._conversation.batches:
                batch.visible = True
        self.refresh()

    async def _reconcile(self) -> None:
        async with self._io_lock:
            with self._state_lock:
                target, reaction = self._target, self._conversation.reaction
                lists = [
                    (batch, render_batch(batch, self._wording), batch.finished)
                    for batch in self._conversation.batches
                    if batch.visible
                ]
            await self._show_reaction(target, reaction)
            for batch, text, finished in lists:
                await self._show_list(batch, text)
                if finished and batch.posted_text == text:
                    self._forget_if_picked_up(batch)

    async def _show_reaction(self, target: Any, reaction: Reaction) -> None:
        wanted = (target, reaction)
        if _same_reaction(wanted, self._shown):
            return
        if self._shown:
            message, shown_reaction = self._shown
            await self._adapter._remove_reaction(message, shown_reaction.value)
            self._shown = None
        if await self._adapter._add_reaction(target, reaction.value):
            self._shown = wanted
        elif target is not self._fallback:
            # A thread that was not started from a message has nothing to react to.
            self._target = self._fallback
            await self._show_reaction(self._fallback, reaction)

    async def _show_list(self, batch: Batch, text: str) -> None:
        if text == batch.posted_text:
            return
        if batch.message_id is None:
            result = await self._adapter.send(self._chat_id, text)
            batch.message_id = result.message_id if result.success else None
        else:
            result = await self._adapter.edit_message(self._chat_id, batch.message_id, text)
        if result.success:
            batch.posted_text = text
        else:
            logger.warning("better-chat: could not show the subagent list: %s", result.error)

    def _forget_if_picked_up(self, batch: Batch) -> None:
        with self._state_lock:
            if batch.picked_up and batch in self._conversation.batches:
                self._conversation.batches.remove(batch)


def _same_reaction(wanted: tuple[Any, Reaction], shown: tuple[Any, Reaction] | None) -> bool:
    """Discord hands out a different object each time for the same message, so compare ids."""
    return shown is not None and wanted[0].id == shown[0].id and wanted[1] is shown[1]
