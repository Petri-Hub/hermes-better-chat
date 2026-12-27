"""Hermes directory-plugin entrypoint for better-chat."""

# Hermes loads this folder as a package. pytest imports this file on its own, with no package.
if __package__:
    from .src.better_chat import register

    __all__ = ["register"]
