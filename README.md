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

## About

> **TL;DR:** a plugin for [Hermes Agent](https://hermes-agent.nousresearch.com/) that makes chatting with your agent on Discord look and feel better. Hermes marks a message ✅ when the agent's turn ends, even if subagents have only just started, so this shows what is really going on, in a way anyone in the channel can read.

## How it works

<p align="center">
  <img src="assets/how-it-works.svg" alt="A Discord message reaches Hermes, which fires hooks. plugin.py uses inbox.py and sessions.py to find the chat and updates tracker.py. display.py reads that state, uses render.py to write the list, and updates the reaction and list on Discord." />
</p>

Hermes reports what happens through hooks. The plugin keeps track of each conversation, then makes Discord match it: one reaction on your message, and a live list when the agent splits the work between subagents.

## Features

<table>
  <tr>
    <td align="center" width="50%">
      <strong><a href="#thread-status">Thread status →</a></strong><br>
      One reaction on your message that says where things stand.
    </td>
    <td align="center" width="50%">
      <strong><a href="#subagent-view">Subagent view →</a></strong><br>
      A live list of who is doing what, under the agent's reply.
    </td>
  </tr>
  <tr>
    <td align="center" valign="top"><a href="#thread-status"><img src="assets/thread-status.png" width="100%" alt="A Discord message with an hourglass reaction and the thread the agent opened under it." /></a></td>
    <td align="center" valign="top"><a href="#subagent-view"><img src="assets/subagents-working.png" width="100%" alt="The agent's reply inside the thread, followed by a list of three subagents: one done, two still working." /></a></td>
  </tr>
</table>

### Thread status

The reaction sits on the message that opened the thread, because that is the one the channel shows, so a glance down the channel tells the state of every thread. Outside a thread it goes on the last message you sent.

| Reaction | Meaning |
|:---:|---|
| ⏳ | Working on it, including while subagents run and while the agent writes up what they found |
| ✅ | Done, and the answer is in the thread |
| ❌ | Something broke and the agent couldn't finish |
| ⏸️ | You stopped it with `/stop` while it was working on its reply |
| ❓ | The agent asked you something and is waiting for the answer, either with Hermes' `clarify` tool or by ending its reply with a question |

**The agent needs you.** A question turns the reaction into a question mark until you answer. A reply counts as a question when its last line ends with `?`.

<p align="center">
  <img src="assets/question.png" width="100%" alt="A Discord message with a question mark reaction, and the agent asking whether the hood should be up or down." />
</p>

### Subagent view

When the agent delegates, the rest goes like this:

1. The agent replies as usual.
2. A list of its subagents is posted right under that reply, under a **🤖 3 agents working** header, one numbered line per agent, each with ⏳.
3. Every subagent that finishes gets ✅ and how long it took. The message is edited in place, so nobody is notified.
4. Once all of them have finished, the header changes to **🤖 3 agents finished** in 4 min and every line stays, so you can see who did what and how long it took.
5. The agent writes up the result, and only then does your message get its ✅.

<table>
  <tr>
    <td align="center" width="50%">
      <strong>All done</strong><br>
      The header gives the total time, and the lines stay.
    </td>
    <td align="center" width="50%">
      <strong>One failed</strong><br>
      You can see which agent didn't work.
    </td>
  </tr>
  <tr>
    <td align="center" valign="top"><img src="assets/subagents-done.png" width="100%" alt="The finished list, headed '3 agents finished in 4 min', above the agent's answer." /></td>
    <td align="center" valign="top"><img src="assets/subagents-failed.png" width="100%" alt="The list where the cape subagent failed. Its line shows a cross and 'didn't work'." /></td>
  </tr>
</table>

The images are renderings of Discord, made to show the idea. Fonts and spacing in your client will differ a little.

## Philosophy

**Written for the person who asked.**  
No tool names, file paths, prompts or token counts. If someone who has never programmed wouldn't say it, it doesn't show up.

**Done means done.**  
A check mark that appears before the work is finished is worse than no check mark, because people stop trusting it.

**Quiet.**  
One reaction and at most one extra message per delegation, in small grey text. Progress is an edit, and edits don't ping anyone.

## What's inside

```sh
├── .github/workflows    # lint and tests on every pull request
├── assets               # the diagram, as an editable Excalidraw file and its SVG, and the screenshots
├── docs/DESIGN.md       # decisions, and what was verified against Hermes
├── src/better_chat
│   ├── __init__.py      # reads the settings and registers the hooks
│   ├── plugin.py        # turns Hermes hooks into events
│   ├── inbox.py         # matches a Discord message to its session
│   ├── sessions.py      # the conversations being followed, with a size limit
│   ├── tracker.py       # what is happening, and which reaction that means
│   ├── render.py        # the subagent list as Discord markdown
│   └── display.py       # makes Discord match: reactions, posting, editing
├── tests                # hooks in, reactions and messages out
├── __init__.py          # the entrypoint Hermes loads
└── plugin.yaml          # the manifest Hermes reads
```

## Technologies

| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | Technology | Used for |
|:---:|---|---|
| <img src="https://cdn.simpleicons.org/python" width="20" height="20" alt="" /> | Python | The plugin itself, with no runtime dependencies |
| <img src="https://cdn.simpleicons.org/discord" width="20" height="20" alt="" /> | Discord | Where the reactions and the list show up |
| <img src="https://cdn.simpleicons.org/uv" width="20" height="20" alt="" /> | uv | Environment and dev dependencies |
| <img src="https://cdn.simpleicons.org/ruff" width="20" height="20" alt="" /> | Ruff | Linting and formatting |
| <img src="https://cdn.simpleicons.org/pytest" width="20" height="20" alt="" /> | pytest | Tests |
| <img src="https://cdn.simpleicons.org/githubactions" width="20" height="20" alt="" /> | GitHub Actions | Running all of the above on every pull request |

## Roadmap

What's already in place:

- ✅ One status reaction on the user's message
- ✅ Live subagent list under the reply, kept after everything finishes
- ✅ A header, a tree and numbered agents, so the list reads as agents at work
- ✅ English and Brazilian Portuguese
- ✅ ❓ for plain-text questions, and the reaction kept on the thread's first message
- ✅ ⏸️ when you stop the agent
- ✅ A limit on how much is kept in memory

Still open:

- ⬜ A separate look for subagents that were stopped, which today read as "didn't work"
- ⬜ Clean up a ⏳ left behind by a gateway restart
- ⬜ ⏸️ when you stop while only subagents are running

## Getting started

### Prerequisites

- [Hermes Agent](https://hermes-agent.nousresearch.com/docs/) v0.23.1, with Discord already working
- To work on the plugin: Python 3.11 or newer and [uv](https://docs.astral.sh/uv/)

### Setup

1. Install and enable the plugin:

   ```bash
   # Install the plugin from GitHub and enable it.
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
# Disable the plugin, keeping its settings.
hermes plugins disable better-chat
```

Your `settings` stay in `config.yaml` for when you enable it again. To get Hermes' own 👀 and ✅ back, set `discord.reactions: true`.

### Things to know

- **Subagents have to run in the background**, which is what Hermes does on Discord by default. With `delegation.gateway_mode: inline`, or with interim messages turned off, they run inside the turn and no list is posted.
- **It uses a few Hermes internals**, mainly the Discord adapter's reaction methods, because the plugin API can add a reaction but not remove one. After upgrading Hermes, send the agent a message and check that the ⏳ still turns into a ✅.
- **⏸️ needs a turn in progress.** If you `/stop` after the agent has replied and only its subagents are running, Hermes doesn't tell the plugin, so you get ⏳ and then usually ✅.
- **A question is detected by its last line.** A reply that ends with `?` while subagents are still running stays ⏳, and one that asks something in the middle of a longer message is not noticed.
- **State is in memory.** If the gateway restarts in the middle of a task, that message keeps its ⏳.
- **Memory has a ceiling.** It follows the 256 most recently used conversations. A thread left idle for longer than that is treated as new, so its opening message can end up showing an old ✅ next to the new ⏳.
- **It doesn't replace tool progress.** If you also want Hermes' own "running terminal…" messages gone, set `display.platforms.discord.tool_progress: off`.
- **Profiles are independent.** On a gateway that serves several profiles, only the ones that enable the plugin get reactions and lists.

## Commands

```bash
# Install the dev dependencies pinned in uv.lock.
uv sync --locked
```

```bash
# Check the Python code with Ruff.
uv run ruff check .
```

```bash
# Check the Python formatting.
uv run ruff format --check .
```

```bash
# Run the tests, which need neither Hermes nor Discord.
uv run pytest
```

## References

- [Hermes Agent](https://hermes-agent.nousresearch.com/docs/): the agent framework
- [Hermes plugins](https://hermes-agent.nousresearch.com/docs/user-guide/features/plugins): how plugins are installed and loaded
- [Discord markdown](https://support.discord.com/hc/en-us/articles/210298617): including `-#`, the small grey text the list is written in
- [pepper](https://github.com/Petri-Hub/pepper): how one set of Hermes agents is configured, including this plugin
