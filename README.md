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

> **TL;DR:** a plugin for [Hermes Agent](https://hermes-agent.nousresearch.com/) that makes chatting with your agent on Discord feel better. Each thread shows whether the agent is working, finished, stuck or waiting for you, a clearer subagent view shows who is still working and what is going on, and the agent's tool messages stay out of the way.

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
  <tr>
    <td align="center" width="50%">
      <strong><a href="#tool-messages">Quoted tool messages →</a></strong><br>
      The agent's tool lines, set apart from what it says.
    </td>
    <td align="center" width="50%">
      <strong><a href="#tool-messages">Cleared tool messages →</a></strong><br>
      Once the reply arrives, only the conversation stays.
    </td>
  </tr>
  <tr>
    <td align="center" valign="top"><a href="#tool-messages"><img src="assets/tools-quoted.png" width="100%" alt="The agent's message followed by four tool lines inside a block quote." /></a></td>
    <td align="center" valign="top"><a href="#tool-messages"><img src="assets/tools-cleared.png" width="100%" alt="The same message followed by the reply, with the tool lines gone." /></a></td>
  </tr>
</table>

### Thread status

One reaction on your message that tells whether the agent is working, done, stuck, paused or waiting for you.

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Done</strong><br>
      A check mark, only once the answer is in the thread.
    </td>
    <td align="center" width="50%">
      <strong>Needs you</strong><br>
      A question mark until you answer. A reply that ends with <code>?</code> counts.
    </td>
  </tr>
  <tr>
    <td align="center" valign="top"><img src="assets/thread-done.png" width="100%" alt="A Discord message with a check mark reaction and its finished thread." /></td>
    <td align="center" valign="top"><img src="assets/thread-question.png" width="100%" alt="A Discord message with a question mark reaction and its thread." /></td>
  </tr>
</table>

The reaction sits on the message that opened the thread, because that is the one the channel shows, so a glance down the channel tells the state of every thread. Outside a thread it goes on the last message you sent.

| Reaction | Meaning |
|:---:|---|
| ⏳ | Working on it, including while subagents run and while the agent writes up what they found |
| ✅ | Done, and the answer is in the thread |
| ❌ | Something broke and the agent couldn't finish |
| ⏸️ | You stopped it, or its work was interrupted |
| ❓ | The agent asked you something and is waiting for the answer, either with Hermes' `clarify` tool or by ending its reply with a question |

### Subagent view

A small live list under the agent's reply that shows who is still working, on what, and how it went.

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

When the agent delegates, it goes like this:

1. The agent replies as usual.
2. A list of its subagents is posted right under that reply, under a **🤖 3 agents working** header, one numbered line per agent, each with ⏳.
3. Every subagent that finishes gets ✅ and how long it took, ❌ if it failed or ⏸️ if it was stopped. The message is edited in place, so nobody is notified.
4. Once all of them have finished, the header changes to **🤖 3 agents finished** in 4 min and every line stays, so you can see who did what and how long it took.
5. The agent writes up the result, and only then does your message get its ✅.

### Tool messages

Hermes can post a line for each tool the agent runs. The agent also writes short notes between those tools. These improvements keep both from getting in the way of the conversation.

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Quoted</strong><br>
      Set apart from what the agent says.
    </td>
    <td align="center" width="50%">
      <strong>Cleared</strong><br>
      Removed once the reply arrives.
    </td>
  </tr>
  <tr>
    <td align="center" valign="top"><img src="assets/tools-quoted.png" width="100%" alt="The agent's message followed by four tool lines inside a block quote." /></td>
    <td align="center" valign="top"><img src="assets/tools-cleared.png" width="100%" alt="The same message followed by the reply, with the tool lines gone." /></td>
  </tr>
</table>

Everything here is off until you turn it on. The first is Hermes' own display setting, the rest are the plugin's settings:

| Setting | What it does |
|---|---|
| `cleanup_progress: true` | Removes the tool lines once the reply arrives |
| `quote_tool_progress: true` | Quotes the tool lines |
| `fold_interim_messages: true` | Moves the notes between tools into a collapsed section of the reply, between its text and the footer |
| `show_turn_stats: true` | Adds a section with where the turn's time went, the tools it used, what failed and which files its file tools changed |
| `show_thinking: true` | Adds a section with the model's latest reasoning |
| `details_min_tool_calls`, `details_min_seconds` | Keep the sections for turns that reach either one. Shorter turns keep their notes as messages |
| `pretty_footer: true` | Restyles Hermes' footer on every reply, with icons and a readable model name |

When a section doesn't fit, its oldest entries are left out and a line says how many. Statistics and reasoning appear only on replies that used tools, and show technical detail. A task that fails or that you stop keeps its notes as they are.

The images are renderings of Discord, made to show the idea. Fonts and spacing in your client will differ a little.

## Philosophy

**Written for the person who asked.**  
Unless you turn statistics or reasoning on: no tool names, file paths, errors or prompts. If someone who has never programmed wouldn't say it, it doesn't show up.

**Done means done.**  
A check mark that appears before the work is finished is worse than no check mark, because people stop trusting it.

**Quiet.**  
One reaction and at most one extra message per delegation, in small grey text. Progress is an edit, and edits don't ping anyone.

## What's inside

```sh
├── .github/workflows    # lint and tests on every pull request
├── assets               # the diagram, as an editable Excalidraw file and its SVG, and the screenshots
├── docs
│   ├── DESIGN.md        # decisions, and what was verified against Hermes
│   └── GOTCHAS.md       # limits and things that can surprise you
├── src/better_chat
│   ├── __init__.py      # registers the hooks
│   ├── settings.py      # what a profile turned on
│   ├── plugin.py        # turns Hermes hooks into events
│   ├── inbox.py         # matches a Discord message to its session
│   ├── sessions.py      # the conversations being followed
│   ├── tracker.py       # what is happening, and which reaction that means
│   ├── display.py       # makes Discord match: reactions and the list
│   ├── subagent_list.py # the list as Discord markdown
│   ├── adapter.py       # applies the changes to Hermes a profile asked for
│   ├── tool_progress.py # quotes and clears Hermes' tool messages
│   ├── notes.py         # remembers the messages sent between tools
│   ├── replies.py       # sends the reply with its sections in it
│   ├── sections.py      # what goes in the sections, cut to fit
│   ├── turn.py          # what one turn did
│   ├── turn_stats.py    # that, as statistics
│   ├── footer.py        # restyles the line under a reply
│   ├── discord_api.py   # Discord message parts discord.py lacks
│   ├── wording.py       # every sentence, in each language
│   └── bounded.py       # a mapping with a size limit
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
- ✅ A question reaction for plain-text questions, and the reaction kept on the thread's first message
- ✅ A pause reaction when you stop the agent
- ✅ Stopped subagents shown apart from failed ones
- ✅ A limit on how much is kept in memory
- ✅ Tool messages quoted, and cleared after the reply
- ✅ Notes between tool calls folded into one collapsed section
- ✅ A pause reaction when you stop while only subagents are running
- ✅ Turn statistics and reasoning in collapsed sections, and a restyled footer

Better Chat is feature complete. No new features are planned.

## Getting started

### Prerequisites

- [Hermes Agent](https://hermes-agent.nousresearch.com/docs/) v0.23.1 or v1.1.1, with Discord already working

### Setup

First, install the plugin. Hermes downloads it straight from this repository and turns it on:

```bash
# Install the plugin from GitHub and enable it.
hermes plugins install Petri-Hub/hermes-better-chat --enable
```

Next, open your `config.yaml`. Hermes adds its own reactions to messages, so switch those off to keep the two from fighting. This is also where you choose the language of the subagent list, English (`en`) or Brazilian Portuguese (`pt-BR`):

```yaml
discord:
  reactions: false

plugins:
  entries:
    better-chat:
      settings:
        language: en
```

If you use Hermes' tool messages (`display.tool_progress`), you can also quote them and have them cleared after each reply. Both are off unless you ask:

```yaml
display:
  platforms:
    discord:
      cleanup_progress: true

plugins:
  entries:
    better-chat:
      settings:
        quote_tool_progress: true
```

Then tell your agent how to name its subagents. The list shows the first line of each task the agent hands out, so ask for a short title that anyone can understand. Adding this to its `SOUL.md` does it:

```markdown
When you delegate, start every task with a short title on its own line, two to five
words in the user's language, like "Modeling the cape". People see it.
```

Finally, restart the gateway and send your agent a message. You should see an ⏳ appear on it, and a ✅ once the answer is there.

### Turning it off

```bash
# Disable the plugin, keeping its settings.
hermes plugins disable better-chat
```

Your `settings` stay in `config.yaml` for when you enable it again. To get Hermes' own 👀 and ✅ back, set `discord.reactions: true`.

Before relying on it, read the [gotchas](docs/GOTCHAS.md).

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
