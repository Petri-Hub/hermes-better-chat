import pytest

from better_chat.subagent_list import MAX_NAME_LENGTH, format_duration, render_batch, short_name
from better_chat.tracker import Batch, Status, Subagent
from better_chat.wording import WORDINGS

PT = WORDINGS["pt-BR"]


def working(goal: str) -> Subagent:
    return Subagent(goal, goal, started_at=0)


def finished(goal: str, after: float, status: Status = Status.DONE) -> Subagent:
    return Subagent(goal, goal, started_at=0, status=status, finished_at=after)


def test_a_header_and_a_branch_per_subagent_while_any_is_working():
    batch = Batch(
        [
            finished("Escolhendo as cores", after=60),
            working("Desenhando o capuz"),
            finished("Desenhando a capa", after=30, status=Status.FAILED),
        ]
    )

    assert render_batch(batch, PT) == (
        "-# 🤖 **3 agentes trabalhando**\n"
        "-# ├ ✅ **Agente 1** · Escolhendo as cores · 1 min\n"
        "-# ├ ⏳ **Agente 2** · Desenhando o capuz\n"
        "-# └ ❌ **Agente 3** · Desenhando a capa · não deu certo"
    )


def test_a_single_agent_working():
    assert render_batch(Batch([working("Desenhando o capuz")]), PT) == (
        "-# 🤖 **1 agente trabalhando**\n-# └ ⏳ **Agente 1** · Desenhando o capuz"
    )


def test_keeps_every_line_when_all_finished():
    batch = Batch([finished("a", 60), finished("b", 120), finished("c", 240)])

    assert render_batch(batch, PT) == (
        "-# 🤖 **3 agentes terminaram** em 4 min\n"
        "-# ├ ✅ **Agente 1** · a · 1 min\n"
        "-# ├ ✅ **Agente 2** · b · 2 min\n"
        "-# └ ✅ **Agente 3** · c · 4 min"
    )


def test_summary_of_a_single_subagent():
    assert render_batch(Batch([finished("a", 40)]), PT) == (
        "-# 🤖 **1 agente terminou** em 40 s\n-# └ ✅ **Agente 1** · a · 40 s"
    )


def test_the_header_says_so_when_one_failed():
    batch = Batch([finished("a", 60), finished("b", 120, Status.FAILED)])

    assert render_batch(batch, PT) == (
        "-# 🤖 **2 agentes terminaram** · algo não deu certo\n"
        "-# ├ ✅ **Agente 1** · a · 1 min\n"
        "-# └ ❌ **Agente 2** · b · não deu certo"
    )


def test_an_agent_with_no_title_still_gets_a_line():
    batch = Batch([working("")])

    assert render_batch(batch, PT).endswith("└ ⏳ **Agente 1**")


def test_english():
    batch = Batch([finished("a", 60), finished("b", 120)])

    assert (
        render_batch(batch, WORDINGS["en"]).splitlines()[0]
        == "-# 🤖 **2 agents finished** in 2 min"
    )


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0.2, "1 s"), (59, "59 s"), (61, "1 min"), (3600, "1 h"), (3900, "1 h 5 min")],
)
def test_format_duration(seconds, expected):
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("goal", "expected"),
    [
        ("Desenhando o capuz\n\nUse the reference sheet in /tmp/ref.png", "Desenhando o capuz"),
        ("\n  ## **Drawing   the cape**\nmore", "Drawing the cape"),
        ("", ""),
        ("Ping @everyone", "Ping @​everyone"),
    ],
)
def test_short_name(goal, expected):
    assert short_name(goal) == expected


def test_short_name_cuts_a_goal_with_no_title():
    name = short_name("word " * MAX_NAME_LENGTH)

    assert len(name) <= MAX_NAME_LENGTH
    assert name.endswith("…")


def test_a_stopped_agent_is_not_a_failed_one():
    batch = Batch([finished("a", 60), finished("b", 120, Status.STOPPED)])

    assert render_batch(batch, PT) == (
        "-# 🤖 **2 agentes terminaram** · alguns foram parados\n"
        "-# ├ ✅ **Agente 1** · a · 1 min\n"
        "-# └ ⏸️ **Agente 2** · b · parado"
    )
