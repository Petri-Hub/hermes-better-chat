"""The whole plugin, driven by the hooks Hermes fires, against a fake Discord adapter."""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from better_chat import discord_api
from better_chat import display as display_module
from better_chat import inbox as inbox_module
from better_chat import replies as replies_module
from better_chat import sessions as sessions_module
from better_chat import tracker as tracker_module
from better_chat.plugin import BetterChat
from better_chat.settings import Settings
from better_chat.wording import WORDINGS

KEY = "discord:thread-1"
PARENT = "parent-session"


class FakeMessage:
    """Discord returns a new object each time for the same message, so reactions live elsewhere."""

    def __init__(self, id, discord, channel=None, exists=True):
        self.id, self.channel, self.exists = id, channel, exists
        self._discord = discord

    @property
    def reactions(self) -> list[str]:
        return self._discord.setdefault(self.id, [])

    def add_reaction(self, emoji):
        raise AssertionError("the plugin reacts through the adapter")


class FakeChannel:
    """The channel a thread was started in."""

    def __init__(self, discord, starter_exists=True):
        self._discord, self._starter_exists = discord, starter_exists

    def get_partial_message(self, id):
        return FakeMessage(str(id), self._discord, exists=self._starter_exists)


class FakeAdapter:
    def __init__(self):
        self.messages: dict[str, str] = {}
        self.after_reply = []

    async def _add_reaction(self, message, emoji):
        if not message.exists:
            return False
        message.reactions.append(emoji)
        return True

    async def _remove_reaction(self, message, emoji):
        message.reactions.remove(emoji)
        return True

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        message_id = str(len(self.messages) + 1)
        self.messages[message_id] = content
        return SimpleNamespace(success=True, message_id=message_id, error=None)

    async def edit_message(self, chat_id, message_id, content):
        self.messages[message_id] = content
        return SimpleNamespace(success=True, message_id=message_id, error=None)

    def register_post_delivery_callback(self, session_key, callback, *, generation):
        self.after_reply.append(callback)


class Chat:
    """A user talking to an agent. Each method fires the hooks Hermes would."""

    def __init__(self):
        self.adapter = FakeAdapter()
        self.runner = SimpleNamespace(
            _gateway_loop=None,
            _delivery_adapter_for=lambda source: self.adapter,
            _current_session_run_generation=lambda key: 1,
        )
        self.now = 0.0
        self.plugin = BetterChat(
            WORDINGS["pt-BR"], current_session_key=lambda: KEY, clock=lambda: self.now
        )
        self.hooks = self.plugin.hooks()
        self.messages_sent = 0
        self.discord: dict[str, list[str]] = {}
        self.thread_id: str | None = None

    def fire(self, hook, **kwargs):
        self.hooks[hook](**kwargs)

    def says(self, platform="discord", admitted=True):
        """A message in a channel, where every message answered gets its own reaction."""
        return self._send(
            FakeMessage(str(1000 + self.messages_sent + 1), self.discord), None, platform, admitted
        )

    def says_in_a_thread(self, starter_exists=True):
        """The first call is the message that opens the thread, later ones are inside it."""
        channel = FakeChannel(self.discord, starter_exists)
        message_id = str(1000 + self.messages_sent + 1)
        self.thread_id = self.thread_id or message_id
        inside = SimpleNamespace(parent=channel)
        in_channel = message_id == self.thread_id
        message = FakeMessage(message_id, self.discord, channel=None if in_channel else inside)
        return self._send(message, self.thread_id)

    def _send(self, message, thread_id, platform="discord", admitted=True):
        self.messages_sent += 1
        source = SimpleNamespace(
            platform=SimpleNamespace(value=platform), chat_id="thread-1", thread_id=thread_id
        )
        event = SimpleNamespace(source=source, message_id=message.id, raw_message=message)
        self.fire("pre_gateway_dispatch", event=event, gateway=self.runner)
        if admitted:
            self.fire("post_gateway_admission", session_key=KEY, message_id=message.id)
        self.turn_starts()
        return message

    def turn_starts(self):
        self.fire("pre_llm_call", session_id=PARENT)

    def replies(self, text):
        self.fire("post_llm_call", session_id=PARENT, assistant_response=text)

    def turn_ends(self, completed=True, interrupted=False):
        self.fire("on_session_end", session_id=PARENT, completed=completed, interrupted=interrupted)

    def reply_is_delivered(self):
        callbacks, self.adapter.after_reply = self.adapter.after_reply, []
        for callback in callbacks:
            callback()

    def delegates(self, *goals, mode="background"):
        for goal in goals:
            self.fire(
                "subagent_start", parent_session_id=PARENT, child_session_id=goal, child_goal=goal
            )
        self.fire(
            "post_tool_call",
            tool_name="delegate_task",
            session_id=PARENT,
            result=json.dumps({"mode": mode}),
        )

    def subagent_ends(self, goal, at, completed=True):
        self.now = at
        self.fire("on_session_end", session_id=goal, completed=completed)

    def batch_ends(self, **statuses):
        for goal, status in statuses.items():
            self.fire("subagent_stop", child_session_id=goal, child_status=status)

    @property
    def posted(self):
        return list(self.adapter.messages.values())


@pytest.fixture
def chat(monkeypatch):
    monkeypatch.setattr(
        display_module.asyncio,
        "run_coroutine_threadsafe",
        lambda coroutine, loop: asyncio.run(coroutine),
    )
    return Chat()


def test_a_message_is_working_until_the_turn_ends(chat):
    message = chat.says()
    assert message.reactions == ["⏳"]

    chat.turn_ends()
    assert message.reactions == ["✅"]


def test_a_turn_that_fails(chat):
    message = chat.says()

    chat.turn_ends(completed=False)
    assert message.reactions == ["❌"]


def test_stopping_the_agent_pauses_the_reaction(chat):
    message = chat.says()

    chat.fire("agent_loop_stopped", session_key=KEY)
    assert message.reactions == ["⏸️"]

    chat.turn_ends(completed=False, interrupted=True)
    assert message.reactions == ["⏸️"]

    chat.turn_starts()
    assert message.reactions == ["⏳"]


def test_a_question_waits_for_the_user(chat):
    message = chat.says()

    chat.fire("pre_tool_call", tool_name="clarify", session_id=PARENT)
    assert message.reactions == ["❓"]

    chat.fire("post_tool_call", tool_name="clarify", session_id=PARENT)
    assert message.reactions == ["⏳"]


def test_other_tools_change_nothing(chat):
    message = chat.says()

    chat.fire("pre_tool_call", tool_name="terminal", session_id=PARENT)
    assert message.reactions == ["⏳"]


def test_other_platforms_are_left_alone(chat):
    message = chat.says(platform="telegram")

    chat.turn_ends()
    assert message.reactions == []


def test_messages_that_were_not_admitted_are_left_alone(chat):
    message = chat.says(admitted=False)

    assert message.reactions == []


def test_the_next_message_takes_over_the_reaction(chat):
    first = chat.says()
    chat.turn_ends()

    second = chat.says()
    assert first.reactions == []
    assert second.reactions == ["⏳"]


def test_delegating_is_not_done(chat):
    message = chat.says()

    chat.delegates("Desenhando o capuz")
    chat.turn_ends()
    assert message.reactions == ["⏳"]


def test_the_list_appears_only_after_the_reply(chat):
    chat.says()
    chat.delegates("Desenhando o capuz", "Escolhendo as cores")
    assert chat.posted == []

    chat.turn_ends()
    assert chat.posted == []

    chat.reply_is_delivered()
    assert chat.posted == [
        "-# 🤖 **2 agentes trabalhando**\n"
        "-# ├ ⏳ **Agente 1** · Desenhando o capuz\n"
        "-# └ ⏳ **Agente 2** · Escolhendo as cores"
    ]


def test_each_line_is_updated_as_its_subagent_ends(chat):
    chat.says()
    chat.delegates("Desenhando o capuz", "Escolhendo as cores")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.subagent_ends("Escolhendo as cores", at=60)
    assert chat.posted == [
        "-# 🤖 **2 agentes trabalhando**\n"
        "-# ├ ⏳ **Agente 1** · Desenhando o capuz\n"
        "-# └ ✅ **Agente 2** · Escolhendo as cores · 1 min"
    ]


def test_the_header_is_updated_in_the_same_message(chat):
    chat.says()
    chat.delegates("a", "b")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.subagent_ends("a", at=60)
    chat.subagent_ends("b", at=240)
    assert chat.posted == [
        "-# 🤖 **2 agentes terminaram** em 4 min\n"
        "-# ├ ✅ **Agente 1** · a · 1 min\n"
        "-# └ ✅ **Agente 2** · b · 4 min"
    ]


def test_a_subagent_that_failed(chat):
    chat.says()
    chat.delegates("a", "b")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.subagent_ends("a", at=60)
    chat.subagent_ends("b", at=120, completed=False)
    assert chat.posted == [
        "-# 🤖 **2 agentes terminaram** · algo não deu certo\n"
        "-# ├ ✅ **Agente 1** · a · 1 min\n"
        "-# └ ❌ **Agente 2** · b · não deu certo"
    ]


def test_the_final_status_comes_from_subagent_stop(chat):
    chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.subagent_ends("a", at=60)
    chat.batch_ends(a="failed")
    assert chat.posted == [
        "-# 🤖 **1 agente terminou** · algo não deu certo\n-# └ ❌ **Agente 1** · a · não deu certo"
    ]


def test_still_working_until_the_agent_has_written_up_the_results(chat):
    message = chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.subagent_ends("a", at=60)
    chat.batch_ends(a="completed")
    assert message.reactions == ["⏳"]

    chat.turn_starts()
    assert message.reactions == ["⏳"]

    chat.turn_ends()
    assert message.reactions == ["✅"]


def test_subagents_that_finish_before_the_reply_is_delivered(chat):
    chat.says()
    chat.delegates("a")
    chat.subagent_ends("a", at=12)
    chat.turn_ends()

    chat.reply_is_delivered()
    assert chat.posted == ["-# 🤖 **1 agente terminou** em 12 s\n-# └ ✅ **Agente 1** · a · 12 s"]


def test_subagents_that_run_inside_the_turn_get_no_list(chat):
    message = chat.says()
    chat.delegates("a", mode="inline")
    chat.turn_ends()
    chat.reply_is_delivered()

    assert chat.posted == []
    assert message.reactions == ["✅"]


def test_a_second_batch_gets_its_own_message(chat):
    chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.reply_is_delivered()
    chat.subagent_ends("a", at=12)
    chat.batch_ends(a="completed")

    chat.turn_starts()
    chat.delegates("b")
    chat.turn_ends()
    chat.reply_is_delivered()

    assert chat.posted == [
        "-# 🤖 **1 agente terminou** em 12 s\n-# └ ✅ **Agente 1** · a · 12 s",
        "-# 🤖 **1 agente trabalhando**\n-# └ ⏳ **Agente 1** · b",
    ]


def test_a_subagent_session_does_not_count_as_a_turn(chat):
    message = chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.reply_is_delivered()
    chat.subagent_ends("a", at=12)

    chat.fire("pre_llm_call", session_id="a")
    chat.turn_ends()
    assert message.reactions == ["⏳"], "only the agent's own turn picks up the results"


def test_a_thread_keeps_its_reaction_on_the_message_that_opened_it(chat):
    first = chat.says_in_a_thread()
    chat.turn_ends()
    assert first.reactions == ["✅"]

    follow_up = chat.says_in_a_thread()
    assert (first.reactions, follow_up.reactions) == (["⏳"], [])

    chat.turn_ends()
    assert (first.reactions, follow_up.reactions) == (["✅"], [])


def test_a_thread_is_still_followed_after_a_restart(chat):
    chat.discord["1001"] = []
    chat.thread_id, chat.messages_sent = "1001", 1  # the thread was opened before the restart

    follow_up = chat.says_in_a_thread()
    assert (chat.discord["1001"], follow_up.reactions) == (["⏳"], [])


def test_a_thread_that_did_not_start_from_a_message_reacts_to_the_latest_one(chat):
    chat.thread_id = "999"

    message = chat.says_in_a_thread(starter_exists=False)
    chat.turn_ends()
    assert message.reactions == ["✅"]


@pytest.mark.parametrize(
    "reply",
    [
        "Should the hood be up or down?",
        "Quer que eu tente?\n\n",
        "Posso seguir **assim**?*",
        "Tá bom？",
    ],
)
def test_a_reply_that_ends_in_a_question_waits_for_an_answer(chat, reply):
    message = chat.says()

    chat.replies(reply)
    chat.turn_ends()
    assert message.reactions == ["❓"]

    chat.turn_starts()
    assert message.reactions == ["⏳"]


@pytest.mark.parametrize("reply", ["Pronto!", "Do you want it? No? Here it is.", ""])
def test_other_replies_are_just_done(chat, reply):
    message = chat.says()

    chat.replies(reply)
    chat.turn_ends()
    assert message.reactions == ["✅"]


def test_a_question_while_subagents_work_is_still_working(chat):
    message = chat.says()
    chat.delegates("a")

    chat.replies("Quer que eu faça mais alguma coisa?")
    chat.turn_ends()
    assert message.reactions == ["⏳"]


def arrives(chat, number):
    """A message is admitted into its own session, and no turn starts yet."""
    message = FakeMessage(f"m-{number}", chat.discord)
    source = SimpleNamespace(
        platform=SimpleNamespace(value="discord"), chat_id="channel", thread_id=None
    )
    event = SimpleNamespace(source=source, message_id=message.id, raw_message=message)
    chat.fire("pre_gateway_dispatch", event=event, gateway=chat.runner)
    chat.fire("post_gateway_admission", session_key=f"key-{number}", message_id=message.id)
    return message


def starts_a_turn(chat, number):
    message = arrives(chat, number)
    chat.plugin._current_session_key = lambda: f"key-{number}"
    chat.fire("pre_llm_call", session_id=f"agent-{number}")
    return message


def converses(chat, number):
    """One whole turn in its own session."""
    starts_a_turn(chat, number)
    chat.fire("on_session_end", session_id=f"agent-{number}", completed=True)


def test_old_sessions_are_dropped(chat, monkeypatch):
    monkeypatch.setattr(sessions_module, "MAX_SESSIONS", 3)

    for number in range(10):
        converses(chat, number)

    kept = [n for n in range(10) if chat.plugin._sessions.get(f"key-{n}")]
    assert kept == [7, 8, 9]


def test_a_busy_session_outlives_idle_ones(chat, monkeypatch):
    monkeypatch.setattr(sessions_module, "MAX_SESSIONS", 3)
    message = chat.says()
    chat.delegates("a")
    chat.turn_ends()

    for number in range(10):
        converses(chat, number)
    chat.plugin._current_session_key = lambda: KEY
    chat.subagent_ends("a", at=12)
    chat.turn_starts()
    chat.turn_ends()

    assert message.reactions == ["✅"]


def test_sessions_are_bounded_even_when_all_are_busy(chat, monkeypatch):
    monkeypatch.setattr(sessions_module, "MAX_SESSIONS", 3)

    for number in range(10):
        starts_a_turn(chat, number)

    kept = [n for n in range(10) if chat.plugin._sessions.get(f"key-{n}")]
    assert kept == [7, 8, 9]


def test_messages_that_never_start_a_turn_are_dropped(chat, monkeypatch):
    monkeypatch.setattr(inbox_module, "MAX_REMEMBERED_MESSAGES", 3)

    for number in range(10):
        arrives(chat, number)

    assert chat.plugin._inbox.take("key-6") is None
    assert chat.plugin._inbox.take("key-7") is not None


def test_lists_that_are_never_shown_are_dropped(chat, monkeypatch):
    monkeypatch.setattr(tracker_module, "MAX_BATCHES", 3)
    chat.says()

    for number in range(10):
        chat.delegates(f"goal-{number}")

    batches = chat.plugin._sessions.get(KEY).conversation.batches
    assert [b.subagents[0].goal for b in batches] == ["goal-7", "goal-8", "goal-9"]


def test_a_dispatch_that_never_reported_back_is_forgotten(chat):
    message = chat.says()
    chat.fire("subagent_start", parent_session_id=PARENT, child_session_id="a", child_goal="a")
    chat.turn_ends()

    chat.turn_starts()
    chat.turn_ends()

    assert message.reactions == ["✅"]


def test_an_interrupted_turn_is_paused_without_a_stop_hook(chat):
    message = chat.says()

    chat.turn_ends(completed=False, interrupted=True)

    assert message.reactions == ["⏸️"]


def test_stopping_only_subagents_stays_paused_after_the_results(chat):
    message = chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.reply_is_delivered()

    chat.fire("on_session_end", session_id="a", completed=False, interrupted=True)
    chat.batch_ends(a="interrupted")
    assert message.reactions == ["⏸️"]
    assert chat.posted == ["-# 🤖 **1 agente parado**\n-# └ ⏸️ **Agente 1** · a · parado"]

    chat.turn_starts()
    assert message.reactions == ["⏳"]
    chat.turn_ends()
    assert message.reactions == ["⏸️"]


def test_a_new_message_after_a_stop_can_be_done(chat):
    chat.says()
    chat.delegates("a")
    chat.turn_ends()
    chat.batch_ends(a="interrupted")

    message = chat.says()
    chat.turn_ends()

    assert message.reactions == ["✅"]


class Consumer:
    """The part of Hermes' stream consumer that sends what the agent says between tool calls."""

    def __init__(self, adapter):
        self.adapter, self.chat_id = adapter, "thread-1"

    async def _send_commentary(self, text):
        return (await self.adapter.send(self.chat_id, text)).success


@pytest.fixture
def folding(chat, monkeypatch):
    """A chat whose profile asked for folding, and what Discord was told to do."""
    consumer = type("FreshConsumer", (Consumer,), {"_send_commentary": Consumer._send_commentary})
    sections, deleted = [], []

    async def post(adapter, channel_id, payload):
        sections.append(payload["components"][0]["items"][0])

    async def delete_message(chat_id, message_id):
        deleted.append(message_id)

    monkeypatch.setattr(discord_api, "post_message", post)
    chat.adapter.delete_message = delete_message
    replies_module.wrap_send(chat.adapter, consumer)
    chat.plugin._settings = Settings(fold_interim_messages=True)
    chat.narrates = lambda *texts: [
        asyncio.run(consumer(chat.adapter)._send_commentary(text)) for text in texts
    ]
    chat.sections, chat.deleted = sections, deleted
    return chat


def finish(chat, reply="Pronto.", send=None, **ending):
    chat.replies(reply)
    chat.turn_ends(**ending)
    if send:
        asyncio.run(chat.adapter.send("thread-1", send, metadata={"notify": True}))
    chat.reply_is_delivered()


def test_notes_move_into_one_section_after_the_reply(folding):
    folding.says()
    folding.narrates("Vou olhar.", "Vou corrigir.")

    finish(folding)

    [item] = folding.sections
    assert item["label"] == "💬 Comentários"
    assert item["components"][0]["content"] == "- Vou olhar.\n- Vou corrigir."
    assert folding.deleted == ["1", "2"]


@pytest.mark.parametrize("ending", [{"completed": False}, {"interrupted": True}])
def test_notes_stay_when_the_turn_did_not_finish(folding, ending):
    folding.says()
    folding.narrates("Vou olhar.")

    finish(folding, **ending)
    folding.says()
    finish(folding)

    assert folding.sections == [] and folding.deleted == []


def test_a_note_that_is_the_reply_stays_in_the_open(folding):
    folding.says()
    folding.narrates("Pronto.")

    finish(folding)

    assert folding.sections == [] and folding.deleted == []


def test_long_notes_keep_the_latest_ones(folding):
    folding.says()
    folding.narrates("a" * 3000, "b" * 3000, "c")

    finish(folding)

    [item] = folding.sections
    content = item["components"][0]["content"]
    assert content.startswith("-# [1 comentário anterior]") and content.endswith("- c")
    assert len(content) <= 4000
    assert folding.deleted == ["1", "2", "3"]


def test_nothing_is_deleted_when_discord_refuses_the_section(folding, monkeypatch):
    async def refuse(*args):
        raise RuntimeError("400")

    monkeypatch.setattr(discord_api, "post_message", refuse)
    folding.says()
    folding.narrates("Vou olhar.", "Vou corrigir.")

    finish(folding)

    assert folding.deleted == []


@pytest.fixture
def joining(folding, monkeypatch):
    """A chat whose replies can carry the sections, and the rich replies Discord received."""
    replies = []

    async def post(adapter, channel_id, payload):
        if len(payload["components"]) == 1:
            folding.sections.append(payload["components"][0]["items"][0])
        else:
            replies.append(payload["components"])
        return {"id": "900"}

    async def record(*args):
        pass

    monkeypatch.setattr(discord_api, "post_message", post)
    monkeypatch.setattr(replies_module, "_record", record)
    monkeypatch.setattr(replies_module, "_sent", lambda ids: SimpleNamespace(success=True))
    adapter = folding.adapter
    adapter.MAX_MESSAGE_LENGTH, adapter._client, adapter._reply_to_mode = 2000, None, "first"
    adapter.format_message = lambda text: text
    adapter.truncate_message = lambda text, length: [text]
    folding.edits = replies
    return folding


def shown(components):
    """The text of each block of a rewritten reply, in order."""
    return [_block(c) for c in components]


def _block(component):
    if component["type"] == discord_api.SEPARATOR:
        return "---"
    if component["type"] == discord_api.COLLAPSIBLE:
        return component["items"][0]["components"][0]["content"]
    return component["content"]


def test_notes_go_between_the_reply_and_its_footer(joining):
    joining.says()
    joining.narrates("Vou olhar.")

    finish(joining, send="Pronto.\n\nmuse-ember-1.1 · 72% · 4m57s")

    [components] = joining.edits
    assert shown(components) == [
        "Pronto.",
        "---",
        "- Vou olhar.",
        "---",
        "-# 🤖 Muse Ember 1.1 ・ 🧠 72% ・ ⏱️ 4m57s",
    ]
    assert joining.sections == [] and joining.deleted == ["1"]


def test_a_long_reply_is_capped_where_hermes_caps_it(joining):
    joining.adapter.truncate_message = lambda text, length: ["um", "dois", "três"]
    joining.adapter._cap_split_chunks = lambda chunks: chunks[:2]
    joining.says()
    joining.narrates("Vou olhar.")

    finish(joining, send="um dois três")

    [components] = joining.edits
    assert shown(components)[0] == "dois"


def test_old_notes_are_left_out_when_the_reply_is_long(joining):
    joining.says()
    joining.narrates("a" * 900, "b" * 900, "c" * 900)

    finish(joining, send="x" * 2000)

    body, _, notes = shown(joining.edits[0])
    assert notes.startswith("-# [1 comentário anterior]")
    assert "a" not in notes.split("\n", 1)[1] and notes.endswith("c" * 900)
    assert len(body) + len(notes) <= 4000


def test_a_reply_that_leaves_no_room_gets_its_section_underneath(joining):
    joining.says()
    joining.narrates("Vou olhar.")

    finish(joining, send="x" * 3900)

    assert joining.edits == [] and len(joining.sections) == 1
    assert joining.adapter.messages["2"] == "x" * 3900


def test_a_reply_discord_refuses_is_sent_plain(joining, monkeypatch):
    async def refuse(*args):
        raise RuntimeError("400")

    monkeypatch.setattr(discord_api, "post_message", refuse)
    joining.says()
    joining.narrates("Vou olhar.")

    finish(joining, send="Pronto.")

    assert joining.adapter.messages["2"] == "Pronto."
    assert joining.deleted == []


def test_quoting_a_rich_message_keeps_its_text(chat):
    quoted = SimpleNamespace(content="", components=[SimpleNamespace(content="Pronto.")])
    message = SimpleNamespace(reference=SimpleNamespace(resolved=quoted))
    event = SimpleNamespace(
        source=SimpleNamespace(platform=SimpleNamespace(value="discord")),
        raw_message=message,
        reply_to_text=None,
        message_id=None,
    )

    chat.fire("pre_gateway_dispatch", event=event, gateway=chat.runner)

    assert event.reply_to_text == "Pronto."


def test_a_comment_with_several_lines_stays_in_one_bullet(folding):
    folding.says()
    folding.narrates("Vou olhar:\nos testes")

    finish(folding)

    assert folding.sections[0]["components"][0]["content"] == "- Vou olhar:\n  os testes"


def works(chat, tools=("terminal",), thought="Preciso olhar os testes."):
    """The hooks a turn fires while it calls the model and its tools."""
    chat.fire(
        "post_api_request",
        session_id=PARENT,
        api_duration=30.0,
        model="muse-ember-1.1",
        context_length=200_000,
        usage={"prompt_tokens": 144_000, "cache_read_tokens": 72_000, "output_tokens": 900},
        assistant_message=SimpleNamespace(reasoning=thought),
    )
    for tool in tools:
        chat.fire("post_tool_call", tool_name=tool, session_id=PARENT, duration_ms=2000)


def items(components):
    return next(c for c in components if c["type"] == discord_api.COLLAPSIBLE)["items"]


def text_of(item):
    return item["components"][0]["content"]


@pytest.fixture
def detailed(joining):
    joining.plugin._settings = replace(
        joining.plugin._settings, show_thinking=True, show_turn_stats=True
    )
    return joining


def test_a_reply_carries_comments_reasoning_and_statistics(detailed):
    detailed.says()
    detailed.narrates("Vou olhar.")
    works(detailed, tools=("terminal", "terminal", "read_file"))
    detailed.now = 100.0

    finish(detailed, send="Pronto.")

    comments, thinking, stats = items(detailed.edits[0])
    assert text_of(comments) == "- Vou olhar."
    assert text_of(thinking) == "- Preciso olhar os testes."
    assert "description" not in stats
    body = text_of(stats)
    assert "**Onde foi o tempo**\n```\n" in body
    assert "Pensando     ███░░░░░░░  30s" in body
    assert "terminal   2×  4s" in body
    assert "deu errado" not in body and "alterados" not in body


def test_statistics_list_what_failed_and_what_changed(detailed):
    detailed.says()
    works(detailed, tools=())
    for tool, more in (
        ("terminal", {"status": "error", "error_message": "command not found: rokit\nmore"}),
        ("write_file", {"args": {"path": "a.md", "content": "um\ndois"}}),
        ("patch", {"args": {"path": "b.py", "old_string": "x\ny", "new_string": "x\nz\nw"}}),
        ("patch", {"args": {"patch": "*** Update File: c.py\n@@\n-old\n+new"}}),
    ):
        detailed.fire("post_tool_call", tool_name=tool, session_id=PARENT, **more)

    finish(detailed, send="Pronto.")

    body = text_of(items(detailed.edits[0])[-1])
    assert "```\nterminal: command not found: rokit\n```" in body
    assert "```diff\n+2    a.md\n+2    b.py\n-1    b.py\n+1    c.py\n-1    c.py\n```" in body


def test_reasoning_gets_a_fifth_of_the_room_when_both_are_long(detailed):
    detailed.says()
    detailed.narrates(*["c" * 400] * 20)
    for _ in range(20):
        works(detailed, thought="r" * 400)

    finish(detailed, send="Pronto.")

    comments, thinking, stats = map(text_of, items(detailed.edits[0]))
    assert comments.startswith("-# [") and "comentários anteriores]" in comments
    assert thinking.startswith("-# [") and "passos de raciocínio anteriores]" in thinking
    assert len(comments) > 3 * len(thinking)
    assert len("Pronto." + comments + thinking + stats) <= 4000


def test_a_reply_that_used_no_tools_stays_plain(detailed):
    detailed.says()

    finish(detailed, send="Oi!")

    assert detailed.edits == [] and detailed.sections == []


@pytest.mark.parametrize(
    "tools, seconds, shown",
    [(1, 10, False), (5, 10, True), (1, 60, True)],
)
def test_sections_wait_for_a_turn_big_enough(detailed, tools, seconds, shown):
    detailed.plugin._settings = replace(
        detailed.plugin._settings, details_min_tool_calls=5, details_min_seconds=60
    )
    detailed.says()
    detailed.narrates("Vou olhar.")
    works(detailed, tools=("terminal",) * tools)
    detailed.now = seconds

    finish(detailed, send="Pronto.")

    assert bool(detailed.edits) is shown
    assert detailed.deleted == (["1"] if shown else [])


def test_a_plain_reply_gets_the_new_footer(joining):
    joining.adapter._better_chat_state.pretty_footer = True
    joining.says()

    finish(joining, send="Oi!\n\nmuse-ember-1.1 · 8% · 1s")

    [reply] = joining.posted
    assert reply == "Oi!\n\n-# 🤖 Muse Ember 1.1 ・ 🧠 8% ・ ⏱️ 1s"
    assert joining.edits == []
