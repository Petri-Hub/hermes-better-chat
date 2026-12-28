"""What a profile turned on, as read from its `config.yaml`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

DEFAULT_LANGUAGE = "en"


@dataclass(frozen=True)
class Settings:
    language: str = DEFAULT_LANGUAGE
    quote_tool_progress: bool = False
    fold_interim_messages: bool = False
    show_thinking: bool = False
    show_turn_stats: bool = False
    details_min_tool_calls: int = 0
    details_min_seconds: int = 0
    pretty_footer: bool = False

    @classmethod
    def read(cls, get_config: Callable[[str, Any], Any]) -> Settings:
        def flag(name: str) -> bool:
            return get_config(name, False) is True

        def count(name: str) -> int:
            value = get_config(name, 0)
            return value if isinstance(value, int) and value > 0 else 0

        return cls(
            language=get_config("language", DEFAULT_LANGUAGE),
            quote_tool_progress=flag("quote_tool_progress"),
            fold_interim_messages=flag("fold_interim_messages"),
            show_thinking=flag("show_thinking"),
            show_turn_stats=flag("show_turn_stats"),
            details_min_tool_calls=count("details_min_tool_calls"),
            details_min_seconds=count("details_min_seconds"),
            pretty_footer=flag("pretty_footer"),
        )

    @property
    def has_sections(self) -> bool:
        return self.fold_interim_messages or self.show_thinking or self.show_turn_stats

    def is_worth_detailing(self, tool_calls: int, seconds: float) -> bool:
        """Whether a turn reaches either of the configured sizes, or none is configured."""
        sizes = [(tool_calls, self.details_min_tool_calls), (seconds, self.details_min_seconds)]
        wanted = [value >= minimum for value, minimum in sizes if minimum]
        return any(wanted) or not wanted
