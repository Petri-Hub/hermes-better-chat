# Gotchas

- **Subagents have to run in the background**, which is what Hermes does on Discord by default. With `delegation.gateway_mode: inline`, or with interim messages turned off, they run inside the turn and no list is posted.
- **It uses a few Hermes internals.** The plugin API can add a reaction but not remove one, so it uses the Discord adapter's reaction methods. For the tool messages it changes Hermes' classes while the gateway runs. After upgrading Hermes, send the agent a message that needs a tool, and check the ⏳, the ✅ and the tool lines.
- **Don't quote twice.** If you already patch Hermes to quote its tool messages, remove that patch before turning `quote_tool_progress` on.
- **Folding notes is for replies that aren't streamed.** With Hermes' `streaming` on, the text between tools is part of the stream and stays as it is. It also needs a Discord client that shows collapsible sections, which Discord added in December 2026.
- **A reply with notes becomes a rich message.** Discord allows 4,000 characters in one, so the oldest notes are left out when the reply is long, it has no link previews, and its notification may not show the text.
- **Reasoning can repeat anything the agent read**, secrets included. Only turn `show_thinking` on where everyone in the channel may see that. It stays empty with models that don't return their reasoning.
- **Statistics cover the agent's own turn.** Subagents' model calls and tools are not counted. Files changed through `terminal` commands are not listed, and error lines can show paths.
- **Clearing needs no setting in the plugin.** Hermes v0.23.1 lacks `delete_message` on Discord, so the plugin adds it and `cleanup_progress` works. Newer versions have their own, which it leaves alone. This also lets Hermes delete its own temporary notices if you set `display.ephemeral_system_ttl`.
- **A question is detected by its last line.** A reply that ends with `?` while subagents are still running stays ⏳, and one that asks something in the middle of a longer message is not noticed.
- **State is in memory.** If the gateway restarts in the middle of a task, that message keeps its ⏳.
- **Memory has a ceiling.** It follows the 256 most recently used conversations. A thread left idle for longer than that is treated as new, so its opening message can end up showing an old ✅ next to the new ⏳.
- **It doesn't replace tool progress.** To never show Hermes' "running terminal…" messages at all, set `display.platforms.discord.tool_progress: off`.
- **Profiles are independent.** On a gateway that serves several profiles, only the ones that enable the plugin get reactions and lists.
