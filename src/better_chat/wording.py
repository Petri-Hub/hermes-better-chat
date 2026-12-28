"""Every sentence the plugin writes, in each language it speaks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Phrase:
    one: str
    many: str

    def format(self, count: int, **values: str) -> str:
        return (self.one if count == 1 else self.many).format(count=count, **values)


@dataclass(frozen=True)
class StatsWording:
    title: str
    time: str
    thinking: str
    tool_time: str
    tools: str
    errors: str
    files: str
    others: str
    api_errors: str


@dataclass(frozen=True)
class Wording:
    agent: str
    failed: str
    stopped: str
    working: Phrase
    finished: Phrase
    some_failed: Phrase
    some_stopped: Phrase
    notes: str
    left_out: Phrase
    thoughts: str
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
        notes="💬 Comments",
        left_out=Phrase("-# [1 earlier comment]", "-# [{count} earlier comments]"),
        thoughts="🧠 Reasoning",
        thoughts_left_out=Phrase(
            "-# [1 earlier reasoning step]", "-# [{count} earlier reasoning steps]"
        ),
        stats=StatsWording(
            title="📊 Statistics",
            time="Where the time went",
            thinking="Thinking",
            tool_time="Tools",
            tools="Tools used",
            errors="What failed",
            files="Files changed",
            others="+{count} more",
            api_errors="failed model calls: {count}",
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
        notes="💬 Comentários",
        left_out=Phrase("-# [1 comentário anterior]", "-# [{count} comentários anteriores]"),
        thoughts="🧠 Raciocínio",
        thoughts_left_out=Phrase(
            "-# [1 passo de raciocínio anterior]", "-# [{count} passos de raciocínio anteriores]"
        ),
        stats=StatsWording(
            title="📊 Estatísticas",
            time="Onde foi o tempo",
            thinking="Pensando",
            tool_time="Ferramentas",
            tools="O que foi usado",
            errors="O que deu errado",
            files="Arquivos alterados",
            others="+{count} outros",
            api_errors="chamadas ao modelo com erro: {count}",
        ),
    ),
}
