"""Typed message parsers. Importing this package registers all of them."""

from nox.messages import hdv
from nox.messages.registry import MessageRegistry, registry

__all__ = ["MessageRegistry", "hdv", "registry"]
