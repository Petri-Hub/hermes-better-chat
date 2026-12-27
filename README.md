<h1 align="center">💬 hermes-better-chat</h1>

<br>

<h3 align="center">See what your Hermes agent is doing, without leaving Discord.<br>One reaction on your message, and a live list of its subagents.</h3>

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

> **TL;DR:** A plugin for [Hermes Agent](https://hermes-agent.nousresearch.com/). It puts ⏳ on your message while the agent works and ✅ when it's really done. When the agent splits the job between subagents, it posts them under the reply in small text and ticks each one off as it finishes.

## Why it exists

I build a Roblox game with [Lemon](https://github.com/Petri-Hub/pepper), a Hermes agent that lives in a Discord server with people who don't program. Lemon splits big requests between subagents, and from the outside that looked like this: a reply saying he'd started, a ✅ on the message, and then ten minutes of nothing.

The ✅ was the worst part. Hermes adds it when the agent's turn ends, and a turn that delegates ends right away, so "done" showed up before any of the work had happened. I wanted anyone in the channel to be able to glance at it and know if he's still on it.

## How it works

The reaction sits on the message that opened the thread, because that is the one the channel shows. Anyone scanning the channel sees the state of every thread at a glance. There is only ever one reaction. Outside a thread it goes on the last message you sent.

| Reaction | Meaning |
|:---:|---|
| ⏳ | Working on it, including while subagents run and while the agent writes up what they found |
| ✅ | Done, and the answer is in the thread |
| ❌ | Something broke and the agent couldn't finish |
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

## Notes

- **Subagents have to run in the background**, which is what Hermes does on Discord by default. With `delegation.gateway_mode: inline`, or with interim messages turned off, they run inside the turn and no list is posted.
- **It uses a few Hermes internals**, mainly the Discord adapter's reaction methods, because the plugin API can add a reaction but not remove one. After upgrading Hermes, send the agent a message and check that the ⏳ still turns into a ✅.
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

## What's inside

```text
.
├── plugin.yaml          # manifest Hermes reads
├── __init__.py          # entrypoint Hermes loads
├── src/better_chat/
│   ├── plugin.py        # turns Hermes hooks into events
│   ├── inbox.py         # matches a Discord message to its session
│   ├── sessions.py      # the conversations being followed, with a size limit
│   ├── tracker.py       # what is happening, and which reaction that means
│   ├── render.py        # the subagent list as Discord markdown
│   └── display.py       # makes Discord match: reactions, posting, editing
├── tests/               # hooks in, reactions and messages out
├── docs/DESIGN.md       # decisions, and what was verified against Hermes
└── assets/              # the images in this README
```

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

### Open

- ⬜ A separate look for subagents that were stopped, which today read as "didn't work"
- ⬜ Clean up a ⏳ left behind by a gateway restart

## Related projects

- [pepper](https://github.com/Petri-Hub/pepper): the Hermes agents this was made for, and how they're configured
- [lemon-pairing](https://github.com/Petri-Hub/lemon-pairing): another Hermes plugin for Lemon, which connects him to Roblox Studio
- [roblox-with-swe](https://github.com/Petri-Hub/roblox-with-swe): the game Lemon helps build

## License

This repository is licensed under the [MIT License](LICENSE).

## References

- [Hermes Agent](https://hermes-agent.nousresearch.com/docs/): the agent framework
- [Hermes plugins](https://hermes-agent.nousresearch.com/docs/user-guide/features/plugins): how plugins are installed and loaded
- [Discord markdown](https://support.discord.com/hc/en-us/articles/210298617): including `-#`, the small grey text the list is written in
