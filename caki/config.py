"""Application configuration and recent conversion history persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_HISTORY = 10


@dataclass
class HistoryEntry:
    source: str
    outputs: list[str]
    action: str
    timestamp: str
    output_dir: str | None = None


@dataclass
class AppConfig:
    hotkey: str = "Alt+Q"
    dwg_version: str = "ACAD2018"
    compression_quality: str = "balanced"
    auto_copy_clipboard: bool = False
    auto_check_updates: bool = True
    tool_paths: dict[str, str] = field(default_factory=dict)
    favorite_slices: dict[str, list[str]] = field(default_factory=dict)
    recent_history: list[HistoryEntry] = field(default_factory=list)

    def add_history(self, entry: HistoryEntry) -> None:
        self.recent_history.insert(0, entry)
        if len(self.recent_history) > MAX_HISTORY:
            self.recent_history = self.recent_history[:MAX_HISTORY]


def default_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / ".caki"
    return base / "Caki" / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    cfg_path = path or default_config_path()
    if not cfg_path.exists():
        return AppConfig()
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppConfig()

    history_items: list[HistoryEntry] = []
    for item in raw.get("recent_history", [])[:MAX_HISTORY]:
        if isinstance(item, dict):
            history_items.append(
                HistoryEntry(
                    source=str(item.get("source", "")),
                    outputs=[str(p) for p in item.get("outputs", [])],
                    action=str(item.get("action", "")),
                    timestamp=str(item.get("timestamp", "")),
                    output_dir=item.get("output_dir"),
                )
            )

    return AppConfig(
        hotkey=str(raw.get("hotkey", "Alt+Q")),
        dwg_version=str(raw.get("dwg_version", "ACAD2018")),
        compression_quality=str(raw.get("compression_quality", "balanced")),
        auto_copy_clipboard=bool(raw.get("auto_copy_clipboard", False)),
        auto_check_updates=bool(raw.get("auto_check_updates", True)),
        tool_paths={str(k): str(v) for k, v in raw.get("tool_paths", {}).items()},
        favorite_slices={
            str(k): [str(x) for x in v]
            for k, v in raw.get("favorite_slices", {}).items()
            if isinstance(v, list)
        },
        recent_history=history_items,
    )


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    cfg_path = path or default_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(cfg)
    cfg_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
