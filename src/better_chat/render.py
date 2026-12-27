"""The subagent list, as Discord markdown. `-# ` is Discord's small grey text."""

from __future__ import annotations

from dataclasses import dataclass

from .tracker import Batch, Status, Subagent

SMALL_TEXT = "-# "
MAX_NAME_LENGTH = 60
SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60
ZERO_WIDTH_SPACE = "​"
MIDDLE_BRANCH = "├"
LAST_BRANCH = "└"
SEPARATOR = " · "
ICONS = {Status.WORKING: "⏳", Status.DONE: "✅", Status.FAILED: "❌", Status.STOPPED: "⏸️"}


@dataclass(frozen=True)
class Phrase:
    one: str
    many: str

    def format(self, count: int, **values: str) -> str:
        return (self.one if count == 1 else self.many).format(count=count, **values)


@dataclass(frozen=True)
class StatsWording:
    title: str
    summary: str
    time: str
    total: str
    model_time: str
    tool_time: str
    slowest_call: str
    context: str
    tokens: str
    input: str
    cached: str
    output: str
    reasoning: str
    tools: str
    others: str
    slowest_tool: str
    model: str
    calls: str
    api_errors: str
    decimal: str


@dataclass(frozen=True)
class Wording:
    agent: str
    failed: str
    stopped: str
    working: Phrase
    finished: Phrase
    some_failed: Phrase
    some_stopped: Phrase
    notes: Phrase
    left_out: Phrase
    thoughts: Phrase
    thoughts_left_out: Phrase
    stats: StatsWording


WORDINGS = {
    "en": Wording(
        agent="Agent",
        failed="didn't work",
        stopped="stopped",
        working=Phrase("🤖 **1 agent working**", "🤖 **{count} agents working**"),
        finished=Phrase(
            "🤖 **1 agent finished** in {duration}",
            "🤖 **{count} agents finished** in {duration}",
        ),
        some_failed=Phrase(
            "🤖 **1 agent finished** · something didn't work",
            "🤖 **{count} agents finished** · something didn't work",
        ),
        some_stopped=Phrase(
            "🤖 **1 agent stopped**",
            "🤖 **{count} agents finished** · some were stopped",
        ),
        notes=Phrase("💬 1 comment while working", "💬 {count} comments while working"),
        left_out=Phrase("-# [1 earlier comment]", "-# [{count} earlier comments]"),
        thoughts=Phrase("🧠 1 reasoning step", "🧠 {count} reasoning steps"),
        thoughts_left_out=Phrase(
            "-# [1 earlier reasoning step]", "-# [{count} earlier reasoning steps]"
        ),
        stats=StatsWording(
            title="📊 Statistics",
            summary="{time} · tools: {tools} · errors: {errors}",
            time="**⏱️ Time**",
            total="Total",
            model_time="Model",
            tool_time="Tools",
            slowest_call="Slowest model call",
            context="**📏 Context**",
            tokens="**🪙 Tokens**",
            input="Input",
            cached="From cache",
            output="Output",
            reasoning="Reasoning",
            tools="**🔧 Tools** ({count}, errors: {errors})",
            others="+{count} other tools",
            slowest_tool="Slowest",
            model="**🤖 Model**",
            calls="Calls",
            api_errors="Failed calls",
            decimal=".",
        ),
    ),
    "pt-BR": Wording(
        agent="Agente",
        failed="não deu certo",
        stopped="parado",
        working=Phrase("🤖 **1 agente trabalhando**", "🤖 **{count} agentes trabalhando**"),
        finished=Phrase(
            "🤖 **1 agente terminou** em {duration}",
            "🤖 **{count} agentes terminaram** em {duration}",
        ),
        some_failed=Phrase(
            "🤖 **1 agente terminou** · algo não deu certo",
            "🤖 **{count} agentes terminaram** · algo não deu certo",
        ),
        some_stopped=Phrase(
            "🤖 **1 agente parado**",
            "🤖 **{count} agentes terminaram** · alguns foram parados",
        ),
        notes=Phrase(
            "💬 1 comentário durante o trabalho", "💬 {count} comentários durante o trabalho"
        ),
        left_out=Phrase("-# [1 comentário anterior]", "-# [{count} comentários anteriores]"),
        thoughts=Phrase("🧠 1 passo de raciocínio", "🧠 {count} passos de raciocínio"),
        thoughts_left_out=Phrase(
            "-# [1 passo de raciocínio anterior]", "-# [{count} passos de raciocínio anteriores]"
        ),
        stats=StatsWording(
            title="📊 Estatísticas",
            summary="{time} · ferramentas: {tools} · erros: {errors}",
            time="**⏱️ Tempo**",
            total="Total",
            model_time="Modelo",
            tool_time="Ferramentas",
            slowest_call="Chamada mais lenta do modelo",
            context="**📏 Contexto**",
            tokens="**🪙 Tokens**",
            input="Entrada",
            cached="Vindo do cache",
            output="Saída",
            reasoning="Raciocínio",
            tools="**🔧 Ferramentas** ({count}, erros: {errors})",
            others="+{count} outras ferramentas",
            slowest_tool="Mais lenta",
            model="**🤖 Modelo**",
            calls="Chamadas",
            api_errors="Chamadas com erro",
            decimal=",",
        ),
    ),
}


def render_batch(batch: Batch, wording: Wording) -> str:
    count = len(batch.subagents)
    lines = [
        f"{_branch(position, count)} {_line(subagent, position, wording)}"
        for position, subagent in enumerate(batch.subagents, start=1)
    ]
    header = _header(batch, wording).format(count, duration=_duration(batch))
    return "\n".join(SMALL_TEXT + line for line in [header, *lines])


def short_name(goal: str) -> str:
    """The first line of the goal, without markdown or anything that could ping people."""
    first_line = next((line for line in goal.splitlines() if line.strip()), "")
    name = " ".join(first_line.strip(" #*_`>-").split())
    if len(name) > MAX_NAME_LENGTH:
        name = name[: MAX_NAME_LENGTH - 1].rstrip() + "…"
    return name.replace("@", "@" + ZERO_WIDTH_SPACE)


def format_duration(seconds: float) -> str:
    if seconds < SECONDS_PER_MINUTE:
        return f"{max(1, round(seconds))} s"
    hours, minutes = divmod(round(seconds / SECONDS_PER_MINUTE), MINUTES_PER_HOUR)
    if not hours:
        return f"{minutes} min"
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


def _branch(position: int, count: int) -> str:
    return LAST_BRANCH if position == count else MIDDLE_BRANCH


def _line(subagent: Subagent, position: int, wording: Wording) -> str:
    icon = ICONS[subagent.status]
    details = [f"**{wording.agent} {position}**", short_name(subagent.goal)]
    if subagent.status is Status.FAILED:
        details.append(wording.failed)
    elif subagent.status is Status.STOPPED:
        details.append(wording.stopped)
    elif subagent.status is Status.DONE:
        details.append(format_duration(subagent.finished_at - subagent.started_at))
    return f"{icon} {SEPARATOR.join(part for part in details if part)}"


def _header(batch: Batch, wording: Wording) -> Phrase:
    if not batch.finished:
        return wording.working
    if batch.has(Status.FAILED):
        return wording.some_failed
    return wording.some_stopped if batch.has(Status.STOPPED) else wording.finished


def _duration(batch: Batch) -> str:
    if not batch.finished:
        return ""
    return format_duration(
        max(s.finished_at for s in batch.subagents) - min(s.started_at for s in batch.subagents)
    )
