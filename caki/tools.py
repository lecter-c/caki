"""Discovery of optional external conversion tools on Windows."""

from __future__ import annotations

import glob
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ToolStatus:
    available: bool
    path: str | None
    label: str = ""
    download_url: str = ""


TOOL_META: dict[str, tuple[str, str]] = {
    "ffmpeg": ("FFmpeg (Video/Ses)", "https://www.gyan.dev/ffmpeg/builds/"),
    "oda": ("ODA File Converter (DXF ↔ DWG)", "https://www.opendesign.com/guestfiles/oda_file_converter"),
    "autocad": ("AutoCAD Core Console (CTB/Pafta)", "https://www.autodesk.com/products/autocad"),
    "libreoffice": ("LibreOffice (Office → PDF)", "https://www.libreoffice.org/download/"),
    "word": ("Microsoft Word (DOCX → PDF)", "https://www.office.com/"),
}


def _first_existing(patterns: list[str]) -> str | None:
    for pattern in patterns:
        matches = sorted(glob.glob(pattern, recursive=True), reverse=True)
        for match in matches:
            if Path(match).is_file():
                return match
    return None


def _check_word_com() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"):
            return True
    except OSError:
        return False


def detect_external_tools(overrides: dict[str, str] | None = None) -> dict[str, ToolStatus]:
    """Detect availability and paths for FFmpeg, ODA, AutoCAD, LibreOffice, and Word."""
    ov = overrides or {}
    results: dict[str, ToolStatus] = {}

    def _resolve(key: str, cmd_names: list[str], patterns: list[str]) -> ToolStatus:
        label, url = TOOL_META[key]
        override = ov.get(key)
        if override and Path(override).is_file():
            return ToolStatus(True, override, label, url)
        for cmd in cmd_names:
            found = shutil.which(cmd)
            if found:
                return ToolStatus(True, found, label, url)
        found = _first_existing(patterns)
        if found:
            return ToolStatus(True, found, label, url)
        return ToolStatus(False, None, label, url)

    results["ffmpeg"] = _resolve(
        "ffmpeg",
        ["ffmpeg"],
        [
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        ],
    )
    results["oda"] = _resolve(
        "oda",
        ["ODAFileConverter"],
        [
            r"C:\Program Files\ODA\ODAFileConverter*\ODAFileConverter.exe",
            r"C:\Program Files (x86)\ODA\ODAFileConverter*\ODAFileConverter.exe",
        ],
    )
    results["autocad"] = _resolve(
        "autocad",
        ["accoreconsole"],
        [
            r"C:\Program Files\Autodesk\AutoCAD*\accoreconsole.exe",
        ],
    )
    results["libreoffice"] = _resolve(
        "libreoffice",
        ["soffice"],
        [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        ],
    )

    word_label, word_url = TOOL_META["word"]
    word_available = _check_word_com()
    results["word"] = ToolStatus(word_available, "COM:Word.Application" if word_available else None, word_label, word_url)

    return results
