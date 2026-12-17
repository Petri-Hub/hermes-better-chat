# Design

## Rules

1. **✅ never shows while anything is still running.** A turn that ends by delegating is not done. Neither is the moment between the last subagent finishing and the agent writing up the result.
2. **One reaction at a time.** The previous one is removed before the next is added, so reaction order never matters.
3. **Only the plugin reacts.** Hermes' built-in 👀/✅ is turned off with `discord.reactions: false`, because it marks a message ✅ as soon as the turn ends.
4. **If a non-technical person wouldn't say it, it doesn't show.** Subagents appear under a short task name, never their prompt, tools or output. This also keeps arguments and tool results, which can hold secrets, out of the channel.

## Scope of v1

In: the reaction and the subagent list, on Discord.

Out: tool progress, other platforms, percentages, cancelling a subagent. ❓ starts with questions asked through Hermes' `clarify` tool; detecting a question written in plain text comes later.

## How it maps to Hermes

| Need | Mechanism |
|---|---|
| A subagent started, and its task | `subagent_start` hook (`child_session_id`, `child_goal`) |
| That subagent finished | `on_session_end` hook for the child's `session_id` |
| That subagent's final status | `subagent_stop` hook (`child_status`), after the whole batch |
| Post the list and update it | `ctx.post_message(text)`, then `handle.edit(text)` |
| Add a reaction | `ctx.platform_actions.add_reaction(...)`, needs `allow_platform_actions` |
| Remove a reaction | Not in the plugin API. The profile's Discord adapter has `_remove_reaction`, the method Hermes uses to clear its own 👀 |

## Spike results

Run on 2026-12-17 against `nousresearch/hermes-agent:v0.23.1`, in a throwaway container.

**Each subagent reports its own end as it happens.** Three subagents with a fake model answering after 3, 10 and 18 seconds:

```
 7.1s  subagent_start  fast, medium, slow
10.3s  on_session_end  fast
17.3s  on_session_end  medium
25.3s  on_session_end  slow
25.3s  subagent_stop   fast, medium, slow
```

`subagent_stop` is the obvious hook and the wrong one for the list: it fires for every child only once the last has finished. Lines are driven by `on_session_end`, and `subagent_stop` is only used to tell success from failure.

**A posted message can be edited from another thread.** A handle from `post_message` carries its own target, so `handle.edit()` worked from a thread with no session bound, through the real Discord adapter and a fake client.

**A reaction can be removed.** `DiscordAdapter._remove_reaction` followed by `_add_reaction` produced a clean ⏳ → ✅ swap against the same fake client. It's a private method, so it's the first thing to check after a Hermes upgrade.

## Still open

- **Which message gets the reaction after a delegation.** Results come back as a new turn with no message from the user, so the original message id has to be remembered per session.
- **Restarts.** A gateway restart mid-task must not leave a ⏳ behind forever.
- **Short task names.** `child_goal` is the subagent's full prompt. The agent needs to be told to start each goal with a short title.
- **A run against a real Discord server.** The spike used a fake Discord client and the CLI for the delegation.
- **Multiplexed gateways.** Several profiles can share one gateway process. The plugin must only act for the profile that enabled it.
