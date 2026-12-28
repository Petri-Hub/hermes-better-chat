# Design

How the files fit together ([editable source](../assets/how-it-works.excalidraw)):

![Hermes fires hooks into plugin.py, which finds the conversation with inbox.py and sessions.py and updates tracker.py. display.py reads that state, uses subagent_list.py to write the list, and updates Discord. adapter.py adjusts Hermes.](../assets/how-it-works.svg)

The diagram shows the reaction and the list. The reply's sections are a second path: `plugin.py` collects each turn in `turn.py`, `sections.py` lays it out, and `replies.py` sends it with the notes that `notes.py` remembered.

## Rules

1. **✅ never shows while anything is still running.** A turn that ends by delegating is not done. Neither is the moment between the last subagent finishing and the agent writing up the result.
2. **One reaction at a time.** The previous one is removed before the next is added, so reaction order never matters.
3. **A thread's state lives on its first message.** That is the message the channel shows next to the thread, so a glance down the channel tells which threads are busy. Outside a thread, each message answered gets its own reaction.
4. **Only the plugin reacts.** Hermes' built-in 👀/✅ is turned off with `discord.reactions: false`, because it marks a message ✅ as soon as the turn ends.
5. **If a non-technical person wouldn't say it, it doesn't show, unless a profile turns it on.** Subagents appear under a short task name, never their prompt, tools or output. By default this also keeps arguments and tool results, which can hold secrets, out of the channel.

## Scope

In: the reaction, the subagent list, the tool messages, the collapsed sections and the footer, on Discord.

Out: other platforms, percentages, cancelling a subagent. The plugin is feature complete.

## How it maps to Hermes

| Need | Mechanism |
|---|---|
| The Discord message to react to | `pre_gateway_dispatch` hook for the message object, `post_gateway_admission` to know the sender was allowed and which session it belongs to. A thread's id is the id of the message it started from, so the first message is reached with `parent.get_partial_message(thread_id)`, which also works after a restart |
| The agent asked a question | `clarify` through `pre_tool_call` and `post_tool_call`, or `post_llm_call`'s `assistant_response` ending in `?` |
| The agent started or finished a turn | `pre_llm_call` and `on_session_end` |
| A subagent started, and its task | `subagent_start` hook (`child_session_id`, `child_goal`) |
| The dispatch was a background one | `post_tool_call` for `delegate_task`, whose result says `"mode": "background"` |
| That subagent finished | `on_session_end` hook for the child's `session_id` |
| That subagent's final status | `subagent_stop` hook (`child_status`), after the whole batch |
| The user stopped the agent | `agent_loop_stopped`, which Hermes fires only while a turn is running. Also an interrupted `on_session_end`, or a `subagent_stop` with `child_status` `interrupted` |
| Quote the tool messages | Wraps `_send_progress_text`, `_edit_progress_message` and `_progress_edit_state` of `GatewayTurnProgressMixin`, only for adapters flagged by a profile that set `quote_tool_progress` |
| Remove the tool messages after the reply | Hermes' `display.cleanup_progress`, after adding `delete_message` to the Discord adapter class when it has none |
| Fold the notes between tool calls | Wraps `GatewayStreamConsumer._send_commentary` and the flagged adapter's `send` to learn the message ids. Wraps the adapter's `send` to send the reply as a rich message with the notes in a Discord collapsible, so it is never edited, then deletes the originals. When that isn't possible, sends the reply as Hermes would and posts the collapsible silently under it |
| Reasoning and statistics of a turn | `post_api_request` (duration, reasoning), `api_request_error` and `post_tool_call`, counted for the agent's own session |
| Post the list under the reply | The adapter's `register_post_delivery_callback`, then `adapter.send` and `adapter.edit_message` |
| Add and remove a reaction | The adapter's `_add_reaction` and `_remove_reaction`, the methods Hermes uses for its own 👀 |

The plugin API has `add_reaction` but no way to remove one, which is why the adapter is used directly. `_add_reaction`, `_remove_reaction`, `runner._gateway_loop` and `runner._delivery_adapter_for` are private to Hermes, so they are the first things to check after an upgrade.

## Memory

A gateway runs for weeks and Hermes has no hook for "this conversation is over", so everything the plugin keeps has a limit:

| What | Limit |
|---|---|
| Sessions | 256, dropping the least recently used idle one first |
| Messages seen or admitted, waiting for a turn | 256 of each |
| Subagent lists per session | 16. Each is forgotten once it is shown and its results are picked up |
| Notes waiting to be folded | 200 per conversation, 256 conversations. Cleared when the next turn starts |
| Subagents still being dispatched | Cleared when the next turn starts |

Sessions are found by scanning those 256, not through extra indexes by session id. There is then nothing to clean up separately when one is dropped.

A dropped session also forgets which reaction it added. If its thread is used again, the new reaction is added next to the old one, the same as after a gateway restart.

## Things that would be easy to get wrong

**`subagent_stop` is the wrong hook for progress.** It fires for every child only once the last has finished. Three subagents answering after 3, 10 and 18 seconds:

```
 7.1s  subagent_start  fast, medium, slow
10.3s  on_session_end  fast
17.3s  on_session_end  medium
25.3s  on_session_end  slow
25.3s  subagent_stop   fast, medium, slow
```

Lines are driven by `on_session_end`, and `subagent_stop` only corrects success or failure.

**The results come back as a turn nobody sent.** When a batch finishes, Hermes starts a new turn to hand the results to the agent, with no user message attached. A batch keeps the reaction at ⏳ until that turn has started, and the reaction stays on the message that asked for the work.

**A subagent fires the same turn hooks as the agent.** Its `pre_llm_call` and `on_session_end` carry its own `session_id`, so they're told apart by the ids seen in `subagent_start`.

## Verified against Hermes

On 2026-12-17, with `nousresearch/hermes-agent:v0.23.1` in a throwaway container: a real gateway with the plugin installed, a scripted model, and a Discord adapter whose network calls were replaced by prints.

```
 6.1s  user sends a message
 7.0s  reaction  ⏳
 7.9s  send      Beleza, vou fazer em três partes ao mesmo tempo.
 7.9s  send      -# ⏳ Escolhendo as cores
                 -# ⏳ Desenhando o capuz
                 -# ⏳ Desenhando a capa
13.8s  edit      -# ✅ Escolhendo as cores · 6 s
                 -# ⏳ Desenhando o capuz
                 -# ⏳ Desenhando a capa
20.8s  edit      -# ✅ Escolhendo as cores · 6 s
                 -# ✅ Desenhando o capuz · 13 s
                 -# ⏳ Desenhando a capa
28.9s  edit      -# 3 agentes terminaram em 21 s
32.2s  reaction  ✅
32.3s  send      Pronto, ficou tudo junto.
```

Also checked the same way:

- `/stop` while subagents were running: the unfinished lines became ❌, and the message got its ✅ after the agent's next turn.
- A multiplexed gateway with two profiles and the plugin enabled in one: only that profile's bot reacted.

Not checked yet: a real Discord server.

On 2026-12-27, the tool message changes were checked in `nousresearch/hermes-agent:v0.23.1` with no network: the plugin loaded through Hermes' plugin manager, the real classes sent and edited tool messages through fake network calls, a flagged adapter got quotes and an unflagged one didn't, and the added `delete_message` ran. No model or real Discord server was involved.
