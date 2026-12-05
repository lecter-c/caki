"""Non-destructive output path and directory helpers."""

from __future__ import annotations

from pathlib import Path


def unique_output_path(source: Path, new_ext: str, suffix: str = "") -> Path:
    """Return a non-colliding output path next to ``source``.

    Preserves Turkish characters and spaces; appends ``_1``, ``_2``, ... on collision.
    """
    ext = new_ext if new_ext.startswith(".") else f".{new_ext}"
    parent = source.parent
    base = f"{source.stem}{suffix}"
    candidate = parent / f"{base}{ext}"
    if not candidate.exists():
        return candidate
    idx = 1
    while True:
        candidate = parent / f"{base}_{idx}{ext}"
        if not candidate.exists():
            return candidate
        idx += 1


def unique_output_dir(source: Path, folder_suffix: str = "_sayfalar") -> Path:
    """Return a non-colliding output directory next to ``source``."""
    parent = source.parent
    base = f"{source.stem}{folder_suffix}"
    candidate = parent / base
    if not candidate.exists():
        return candidate
    idx = 1
    while True:
        candidate = parent / f"{base}_{idx}"
        if not candidate.exists():
            return candidate
        idx += 1
