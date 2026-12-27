<h1 align="center">💬 hermes-better-chat</h1>

<br>

<h3 align="center">A better chat with your Hermes agent on Discord.<br>Small UI and UX improvements that show what is going on.</h3>

<p align="center">
  <a href="https://github.com/Petri-Hub/hermes-better-chat/actions/workflows/ci.yml"><img src="https://github.com/Petri-Hub/hermes-better-chat/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+" />
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Petri-Hub/hermes-better-chat" alt="License" /></a>
  <img src="https://img.shields.io/endpoint?url=https%3A%2F%2Flab-wakapi.petri.zip%2Fapi%2Fcompat%2Fshields%2Fv1%2FPetri%2Fproject%3Ahermes-better-chat%2Finterval%3Aall_time&label=time%20spent&logo=wakatime&logoColor=white&color=blue&cacheSeconds=3600" alt="Time spent" />
</p>

<br>

<p align="center">
  <img src="assets/working.png" width="100%" alt="On the left, a Discord message with an hourglass reaction and the thread the agent opened. On the right, inside the thread, the agent's reply and a list of three subagents: one done, two still working." />
</p>

## About

> **TL;DR:** A plugin for [Hermes Agent](https://hermes-agent.nousresearch.com/) that improves how chatting with your agent looks and feels on Discord, for any Hermes agent.

| Feature | What you see |
|---|---|
| **Thread status** | One reaction that tells whether the agent is working, done, stuck, paused or waiting for you |
| **Subagent view** | A small live list under the reply, ticking off each subagent as it finishes |

More improvements to the chat can land here over time.

## Why it exists

From the chat, it is hard to tell what an agent is up to. Hermes marks a message ✅ when the agent's turn ends, and a turn that hands work to subagents ends right away, so "done" can show up before the work has started. After that there may be minutes of silence.

This plugin is for anyone in the channel, including people who don't program, to be able to glance at it and know where things stand.

## How it works

The reaction sits on the message that opened the thread, because that is the one the channel shows. Anyone scanning the channel sees the state of every thread at a glance. There is only ever one reaction. Outside a thread it goes on the last message you sent.

| Reaction | Meaning |
|:---:|---|
| ⏳ | Working on it, including while subagents run and while the agent writes up what they found |
| ✅ | Done, and the answer is in the thread |
| ❌ | Something broke and the agent couldn't finish |
| ⏸️ | You stopped it with `/stop` while it was working on its reply |
| ❓ | The agent asked you something and is waiting for the answer, either with Hermes' `clarify` tool or by ending its reply with a question |

When the agent delegates, the rest goes like this:

1. The agent replies as usual.
2. A list of its subagents is posted right under that reply, under a **🤖 3 agents working** header, one numbered line per agent, each with ⏳.
3. Every subagent that finishes gets ✅ and how long it took. The message is edited in place, so nobody is notified.
4. Once all of them have finished, the header changes to **🤖 3 agents finished** in 4 min and every line stays, so you can see who did what and how long it took.
5. The agent writes up the result, and only then does your message get its ✅.

## What it looks like

**All done.** The header gives the total time and the lines stay above the answer.

<p align="center">
  <img src="assets/done.png" width="100%" alt="The same conversation finished: a check mark on the message, and the list collapsed to '3 agents finished in 4 min'." />
</p>

**One subagent failed.** The lines stay, so you can see which agent didn't work.

<p align="center">
  <img src="assets/failed.png" width="100%" alt="The same conversation where the cape subagent failed. Its line shows a cross and 'didn't work'." />
</p>

**The agent needs you.** A question turns the reaction into a question mark until you answer. A reply counts as a question when its last line ends with `?`.

<p align="center">
  <img src="assets/question.png" width="100%" alt="A Discord message with a question mark reaction, and the agent asking whether the hood should be up or down." />
</p>

Each image shows the channel on the left and the thread the agent opened on the right. They're renderings of Discord, made to show the idea. Fonts and spacing in your client will differ a little.

## Philosophy

**Written for the person who asked.**<br>
No tool names, file paths, prompts or token counts. If someone who has never programmed wouldn't say it, it doesn't show up.

**Done means done.**<br>
A check mark that appears before the work is finished is worse than no check mark, because people stop trusting it.

**Quiet.**<br>
One reaction and at most one extra message per delegation, in small grey text. Progress is an edit, and edits don't ping anyone.

## Architecture

Hooks come in, the state is updated, and Discord is made to match it.

<p align="center">
  <img src="docs/architecture.png" width="100%" alt="Hermes sends hooks to plugin.py, which uses inbox.py and sessions.py to find the conversation and updates tracker.py. display.py reads that state, uses render.py to write the list, and updates Discord." />
</p>

```text
.
├── plugin.yaml          # manifest Hermes reads
├── __init__.py          # entrypoint Hermes loads
├── src/better_chat/
│   ├── __init__.py      # reads the settings and registers the hooks
│   ├── plugin.py        # turns Hermes hooks into events
│   ├── inbox.py         # matches a Discord message to its session
│   ├── sessions.py      # the conversations being followed, with a size limit
│   ├── tracker.py       # what is happening, and which reaction that means
│   ├── render.py        # the subagent list as Discord markdown
│   └── display.py       # makes Discord match: reactions, posting, editing
├── tests/               # hooks in, reactions and messages out
├── docs/                # design notes and the diagram above
└── assets/              # the screenshots in this README
```

The diagram can be edited by opening [docs/architecture.excalidraw](docs/architecture.excalidraw) in [Excalidraw](https://excalidraw.com). Decisions and what was checked against Hermes are in [docs/DESIGN.md](docs/DESIGN.md).

## Installation

You need Hermes Agent v0.23.1 with Discord already working.

1. Install and enable the plugin:

   ```bash
   hermes plugins install Petri-Hub/hermes-better-chat --enable
   ```

2. In `config.yaml`, turn off Hermes' own reactions so the two don't fight, and pick a language (`en` or `pt-BR`):

   ```yaml
   discord:
     reactions: false

   plugins:
     entries:
       better-chat:
         settings:
           language: en
   ```

3. Add a line to the agent's `SOUL.md`. A subagent's name in the list is the first line of the task it was given, so the agent has to write one worth reading:

   ```markdown
   When you delegate, start every task with a short title on its own line, two to five
   words in the user's language, like "Modeling the cape". People see it.
   ```

4. Restart the gateway.

### Turning it off

```bash
hermes plugins disable better-chat
```

Your `settings` stay in `config.yaml` for when you enable it again. To get Hermes' own 👀 and ✅ back, set `discord.reactions: true`.

## Notes

- **Subagents have to run in the background**, which is what Hermes does on Discord by default. With `delegation.gateway_mode: inline`, or with interim messages turned off, they run inside the turn and no list is posted.
- **It uses a few Hermes internals**, mainly the Discord adapter's reaction methods, because the plugin API can add a reaction but not remove one. After upgrading Hermes, send the agent a message and check that the ⏳ still turns into a ✅.
- **⏸️ needs a turn in progress.** If you `/stop` after the agent has replied and only its subagents are running, Hermes doesn't tell the plugin, so you get ⏳ and then usually ✅.
- **A question is detected by its last line.** A reply that ends with `?` while subagents are still running stays ⏳, and one that asks something in the middle of a longer message is not noticed.
- **State is in memory.** If the gateway restarts in the middle of a task, that message keeps its ⏳.
- **Memory has a ceiling.** It follows the 256 most recently used conversations. A thread left idle for longer than that is treated as new, so its opening message can end up showing an old ✅ next to the new ⏳.
- **It doesn't replace tool progress.** If you also want Hermes' own "running terminal…" messages gone, set `display.platforms.discord.tool_progress: off`.
- **Profiles are independent.** On a gateway that serves several profiles, only the ones that enable the plugin get reactions and lists.

## Technologies

| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | Technology | Used for |
|:---:|---|---|
| <img src="https://cdn.simpleicons.org/python" width="20" height="20" alt="" /> | Python | The plugin itself, with no runtime dependencies |
| <img src="https://cdn.simpleicons.org/discord" width="20" height="20" alt="" /> | Discord | Where the reactions and the list show up |
| <img src="https://cdn.simpleicons.org/uv" width="20" height="20" alt="" /> | uv | Environment and dev dependencies |
| <img src="https://cdn.simpleicons.org/ruff" width="20" height="20" alt="" /> | Ruff | Linting and formatting |
| <img src="https://cdn.simpleicons.org/pytest" width="20" height="20" alt="" /> | pytest | Tests |
| <img src="https://cdn.simpleicons.org/githubactions" width="20" height="20" alt="" /> | GitHub Actions | Running all of the above on every pull request |

## Development

### Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/)

### Checking

```bash
uv sync --locked              # install the dev dependencies
uv run ruff check .           # lint
uv run ruff format --check .  # formatting
uv run pytest                 # tests
```

The tests don't need Hermes or Discord. They fire the hooks Hermes would and assert on what a fake Discord adapter received.

## Roadmap

### Done

- ✅ One status reaction on the user's message
- ✅ Live subagent list under the reply, kept after everything finishes
- ✅ A header, a tree and numbered agents, so the list reads as agents at work
- ✅ English and Brazilian Portuguese
- ✅ ❓ for plain-text questions, and the reaction kept on the thread's first message
- ✅ ⏸️ when you stop the agent
- ✅ A limit on how much is kept in memory

### Open

- ⬜ A separate look for subagents that were stopped, which today read as "didn't work"
- ⬜ Clean up a ⏳ left behind by a gateway restart
- ⬜ ⏸️ when you stop while only subagents are running

## Related projects

- [pepper](https://github.com/Petri-Hub/pepper): how one set of Hermes agents is configured, including this plugin

## License

This repository is licensed under the [MIT License](LICENSE).

## References

- [Hermes Agent](https://hermes-agent.nousresearch.com/docs/): the agent framework
- [Hermes plugins](https://hermes-agent.nousresearch.com/docs/user-guide/features/plugins): how plugins are installed and loaded
- [Discord markdown](https://support.discord.com/hc/en-us/articles/210298617): including `-#`, the small grey text the list is written in
