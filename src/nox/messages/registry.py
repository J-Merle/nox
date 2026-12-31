"""Map ``Any`` type names (``"csrv"``...) to parsers of their value bytes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

Parser = Callable[[bytes], Any]


class MessageRegistry:
    def __init__(self) -> None:
        self._parsers: dict[str, Parser] = {}

    def register(self, type_name: str) -> Callable[[Parser], Parser]:
        def decorator(parser: Parser) -> Parser:
            if type_name in self._parsers:
                raise ValueError(f"parser already registered for {type_name!r}")
            self._parsers[type_name] = parser
            return parser

        return decorator

    def get(self, type_name: str) -> Parser | None:
        return self._parsers.get(type_name)

    @property
    def type_names(self) -> list[str]:
        return sorted(self._parsers)


registry = MessageRegistry()
