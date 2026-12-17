# hermes-better-chat

A [Hermes Agent](https://hermes-agent.nousresearch.com/) plugin that shows, in plain language, whether your agent is done and what it's still working on. Made for Discord servers where the people talking to the agent aren't technical.

> [!NOTE]
> Early days. The design is settled and the risky parts have been tested against Hermes v0.23.1, but there's no plugin to install yet.

## What it does

**A reaction on your message tells you if your request is done.** You can see it from the channel, without opening the thread.

| | |
|:---:|---|
| ⏳ | Working on it, including while subagents are still running |
| ✅ | Done |
| ❌ | It didn't work |
| ❓ | Waiting for you to answer something |

**A small list under the reply tells you what the subagents are doing.** It's one message, edited in place as each one finishes:

```
Beleza, vou fazer em três partes ao mesmo tempo.
-# ⏳ Desenhando o capuz
-# ⏳ Desenhando a capa
-# ✅ Escolhendo as cores · 1 min
```

When they're all done, the list shrinks to a single line:

```
-# 3 agentes terminaram em 4 min
```

No tool names, file paths, tokens or percentages.

## Docs

- [Design](docs/design.md): the rules, the Hermes hooks behind them and what has been verified
