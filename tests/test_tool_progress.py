"""The changes to Hermes' classes, against stand-ins shaped like the ones in v0.23.1."""

import asyncio
from types import SimpleNamespace

from better_chat.tool_progress import QUOTE_FLAG, add_delete_message, wrap_progress_methods


class Base:
    async def delete_message(self, chat_id, message_id):
        return False


def mixin():
    """A fresh class each time, because wrapping changes it."""

    class Mixin:
        def __init__(self):
            self.sent = []

        def _progress_edit_state(self, adapter):
            return SimpleNamespace(adapter=adapter, _progress_len_fn=len)

        async def _send_progress_text(self, st, text):
            self.sent.append(text)

        async def _edit_progress_message(self, st, message_id, content):
            self.sent.append(content)

    return Mixin


def progress(mixin_class, adapter):
    hermes = mixin_class()
    state = hermes._progress_edit_state(adapter)
    asyncio.run(hermes._send_progress_text(state, "a\nb"))
    asyncio.run(hermes._edit_progress_message(state, "1", "c"))
    return hermes.sent, state._progress_len_fn("a\nb")


def test_flagged_adapters_get_quoted_tool_messages_and_count_the_marks():
    wrapped = mixin()
    wrap_progress_methods(wrapped)

    assert progress(wrapped, SimpleNamespace(**{QUOTE_FLAG: True})) == (["> a\n> b", "> c"], 7)


def test_other_profiles_are_left_alone():
    wrapped = mixin()
    wrap_progress_methods(wrapped)

    assert progress(wrapped, SimpleNamespace()) == (["a\nb", "c"], 3)


def test_a_second_profile_does_not_quote_twice():
    wrapped = mixin()
    wrap_progress_methods(wrapped)
    wrap_progress_methods(wrapped)

    assert progress(wrapped, SimpleNamespace(**{QUOTE_FLAG: True}))[0] == ["> a\n> b", "> c"]


def test_a_hermes_that_changed_is_left_alone():
    class Renamed:
        pass

    assert wrap_progress_methods(Renamed) is False


def test_delete_message_is_added_when_missing():
    deleted = []

    async def delete():
        deleted.append("42")

    channel = SimpleNamespace(get_partial_message=lambda id: SimpleNamespace(delete=delete))

    class Adapter(Base):
        _client = object()

        async def _resolve_channel(self, chat_id):
            return channel

    adapter = Adapter()
    add_delete_message(adapter, Base)

    assert asyncio.run(adapter.delete_message("chat", "42")) is True
    assert deleted == ["42"]


def test_a_delete_that_hermes_already_has_is_kept():
    class Adapter(Base):
        async def delete_message(self, chat_id, message_id):
            return "from Hermes"

    adapter = Adapter()
    add_delete_message(adapter, Base)

    assert asyncio.run(adapter.delete_message("chat", "42")) == "from Hermes"
