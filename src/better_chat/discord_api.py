"""The parts of Discord's message format that discord.py does not cover yet.

Component types and flags: https://docs.discord.com/developers/components
"""

from __future__ import annotations

from typing import Any

# Discord's small grey text.
SMALL_TEXT = "-# "
COMPONENTS_V2 = 1 << 15
SILENT = 1 << 12
COLLAPSIBLE = 24
TEXT_DISPLAY = 10
SEPARATOR = 14
LARGE_SPACING = 2
MAX_TEXT = 4000


def text_display(content: str) -> dict:
    return {"type": TEXT_DISPLAY, "content": content}


def divider() -> dict:
    return {"type": SEPARATOR, "divider": True, "spacing": LARGE_SPACING}


def collapsible(items: list[tuple[str, str]]) -> dict:
    """One closed section for each `(label, text)`."""
    return {
        "type": COLLAPSIBLE,
        "items": [{"label": label, "components": [text_display(text)]} for label, text in items],
    }


def silent_message(components: list[dict]) -> dict:
    return {
        "flags": COMPONENTS_V2 | SILENT,
        "components": components,
        "allowed_mentions": {"parse": []},
    }


def reply_message(adapter: Any, components: list[dict], reply_to: str | None) -> dict:
    # A reply pings whom Hermes' own messages may ping.
    mentions = getattr(adapter._client, "allowed_mentions", None)
    payload = {
        "flags": COMPONENTS_V2,
        "components": components,
        "allowed_mentions": mentions.to_dict() if mentions else {"parse": ["users"]},
    }
    if reply_to and adapter._reply_to_mode != "off":
        payload["message_reference"] = {"message_id": str(reply_to), "fail_if_not_exists": False}
    return payload


async def post_message(adapter: Any, channel_id: str, payload: dict) -> dict:
    # discord.py has no collapsible yet, so this calls Discord directly.
    from discord.http import Route

    route = Route("POST", "/channels/{channel_id}/messages", channel_id=channel_id)
    return await adapter._client.http.request(route, json=payload)


def restore_quote(event: Any) -> None:
    """Hermes quotes a message by its plain text, which a rich message does not have."""
    reference = getattr(event.raw_message, "reference", None)
    quoted = getattr(reference, "resolved", None)
    if quoted is None or getattr(event, "reply_to_text", None) or getattr(quoted, "content", None):
        return
    parts = [getattr(c, "content", None) for c in getattr(quoted, "components", [])]
    text = "\n\n".join(part for part in parts if isinstance(part, str))
    if text:
        event.reply_to_text = text
