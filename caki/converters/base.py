"""Base data structures and Converter ABC."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from caki.config import AppConfig
from caki.tools import ToolStatus


@dataclass(frozen=True)
class ConversionAction:
    id: str
    label: str
    category: str
    target_ext: str | None
    multi_merge: bool = False
    priority: int = 50
    requires_tool: str | None = None


@dataclass
class ConversionRequest:
    sources: list[Path]
    action_id: str
    config: AppConfig
    tools: dict[str, ToolStatus]


@dataclass
class ConversionResult:
    success: bool
    outputs: list[Path] = field(default_factory=list)
    message: str = ""
    output_dir: Path | None = None


class Converter(ABC):
    category: str = ""
    supported_extensions: set[str] = set()

    @abstractmethod
    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        """Return valid conversion actions for the given file selection."""

    @abstractmethod
    def convert(self, req: ConversionRequest) -> ConversionResult:
        """Execute ``req.action_id`` on ``req.sources``."""
