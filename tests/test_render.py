import pytest

from better_chat.render import WORDINGS, format_duration, render_batch, short_name
from better_chat.tracker import Batch, Status, Subagent

PT = WORDINGS["pt-BR"]


def working(goal: str) -> Subagent:
    return Subagent(goal, goal, started_at=0)


def finished(goal: str, after: float, status: Status = Status.DONE) -> Subagent:
    return Subagent(goal, goal, started_at=0, status=status, finished_at=after)


def test_one_line_per_subagent_while_any_is_working():
    batch = Batch(
        [
            finished("Escolhendo as cores", after=60),
            working("Desenhando o capuz"),
            finished("Desenhando a capa", after=30, status=Status.FAILED),
        ]
    )

    assert render_batch(batch, PT) == (
        "-# ✅ Escolhendo as cores · 1 min\n"
        "-# ⏳ Desenhando o capuz\n"
        "-# ❌ Desenhando a capa · não deu certo"
    )


def test_collapses_to_one_line_when_all_finished():
    batch = Batch([finished("a", 60), finished("b", 120), finished("c", 240)])

    assert render_batch(batch, PT) == "-# 3 agentes terminaram em 4 min"


def test_summary_of_a_single_subagent():
    assert render_batch(Batch([finished("a", 40)]), PT) == "-# 1 agente terminou em 40 s"


def test_keeps_the_lines_when_one_failed():
    batch = Batch([finished("a", 60), finished("b", 120, Status.FAILED)])

    assert render_batch(batch, PT) == "-# ✅ a · 1 min\n-# ❌ b · não deu certo"


def test_english():
    batch = Batch([finished("a", 60), finished("b", 120)])

    assert render_batch(batch, WORDINGS["en"]) == "-# 2 agents finished in 2 min"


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
    name = short_name("word " * 40)

    assert len(name) <= 60
    assert name.endswith("…")
