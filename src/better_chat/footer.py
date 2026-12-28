"""The line under a reply, rewritten from the one Hermes adds: `model · 9% · 13s`."""

from __future__ import annotations

import re

from .discord_api import SMALL_TEXT

SEPARATOR = " ・ "
# Hermes joins its footer's parts with this.
HERMES_SEPARATOR = " · "
CONTEXT = re.compile(r"\d+%")
DURATION = re.compile(r"<1s|\d+s|\d+m\d\ds")
# Words of a model id that are not just capitalized.
BRANDS = {"gpt": "GPT", "glm": "GLM", "deepseek": "DeepSeek", "minimax": "MiniMax"}


def split_footer(content: str) -> tuple[str, str]:
    """A reply's text and its footer, which is empty when the last line does not look like one."""
    body, separator, last = content.rstrip().rpartition("\n")
    parts = last.split(HERMES_SEPARATOR)
    if separator and body.strip() and any(_is_value(part) for part in parts):
        return body.rstrip(), last
    return content, ""


def restyle_footer(content: str) -> str:
    """The same reply with its footer rendered, or as it is when it has none."""
    body, footer = split_footer(content)
    return f"{body}\n\n{render_footer(footer)}" if footer else content


def render_footer(footer: str) -> str:
    """The footer in small grey text, with an icon for each part and a readable model name."""
    parts = []
    for position, part in enumerate(footer.split(HERMES_SEPARATOR)):
        if CONTEXT.fullmatch(part):
            parts.append(f"🧠 {part}")
        elif DURATION.fullmatch(part):
            parts.append(f"⏱️ {part}")
        elif position == 0 and "/" not in part:
            parts.append(f"🤖 {model_name(part)}")
        else:
            parts.append(part)
    return SMALL_TEXT + SEPARATOR.join(parts)


def model_name(model: str) -> str:
    """`muse-ember-1.1` reads as `Muse Ember 1.1`."""
    words = model.split("-")
    return " ".join(BRANDS.get(word, word[:1].upper() + word[1:]) for word in words)


def _is_value(part: str) -> bool:
    return bool(CONTEXT.fullmatch(part) or DURATION.fullmatch(part))
