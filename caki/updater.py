"""GitHub Releases auto-update checker and one-click installer for Çakı."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from caki import __version__

GITHUB_REPO = "lecter-c/caki"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    tag: str
    download_url: str
    html_url: str
    notes: str = ""


def parse_version(raw: str) -> tuple[int, ...]:
    cleaned = raw.strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    return tuple(int(n) for n in nums) if nums else (0,)


def is_newer_version(remote: str, current: str = __version__) -> bool:
    return parse_version(remote) > parse_version(current)


def check_for_update(current_version: str = __version__, timeout: float = 5.0) -> UpdateInfo | None:
    """Query GitHub latest release API. Returns UpdateInfo if a newer version exists, else None."""
    req = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"Caki/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None

    tag = str(data.get("tag_name", "")).strip()
    if not tag or not is_newer_version(tag, current_version):
        return None

    download_url = ""
    for asset in data.get("assets", []):
        name = str(asset.get("name", ""))
        if name.lower().endswith(".zip") and "windows" in name.lower():
            download_url = str(asset.get("browser_download_url", ""))
            break

    html_url = str(data.get("html_url", f"https://github.com/{GITHUB_REPO}/releases/latest"))
    return UpdateInfo(
        version=tag.lstrip("vV"),
        tag=tag,
        download_url=download_url,
        html_url=html_url,
        notes=str(data.get("body", "")),
    )


def get_install_dir() -> Path | None:
    """Return installation directory when running as frozen Caki.exe, else None."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def build_apply_script(staged_caki_dir: Path, install_dir: Path, current_pid: int) -> str:
    """Build a detached PowerShell script that waits for Caki.exe to exit, mirrors files, and relaunches."""
    src = str(staged_caki_dir.resolve()).replace("'", "''")
    dst = str(install_dir.resolve()).replace("'", "''")
    exe = str((install_dir / "Caki.exe").resolve()).replace("'", "''")
    return (
        "$ErrorActionPreference = 'SilentlyContinue'\n"
        f"Wait-Process -Id {int(current_pid)} -Timeout 15\n"
        "Start-Sleep -Milliseconds 600\n"
        f"robocopy '{src}' '{dst}' /MIR /R:5 /W:1 /NFL /NDL /NJH /NJS | Out-Null\n"
        f"Start-Process -FilePath '{exe}' -WorkingDirectory '{dst}'\n"
    )


def download_and_launch_updater(info: UpdateInfo, install_dir: Path) -> tuple[bool, str]:
    """Download release zip, verify Caki.exe, and launch detached PowerShell swap script."""
    if not info.download_url:
        return False, "Güncelleme paketi (.zip) bulunamadı."

    tmp_root = Path(tempfile.mkdtemp(prefix=f"caki_upd_{info.version}_"))
    zip_path = tmp_root / f"Caki-{info.tag}-Windows.zip"
    extract_dir = tmp_root / "extracted"

    try:
        req = urllib.request.Request(
            info.download_url,
            headers={"User-Agent": f"Caki/{__version__}"},
        )
        with urllib.request.urlopen(req, timeout=180) as resp, zip_path.open("wb") as out:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        staged_caki = extract_dir / "Caki"
        if not (staged_caki / "Caki.exe").is_file():
            return False, "İndirilen pakette Caki.exe bulunamadı."

        script_path = tmp_root / "apply_update.ps1"
        script_path.write_text(
            build_apply_script(staged_caki, install_dir, os.getpid()),
            encoding="utf-8",
        )

        creationflags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
            ],
            creationflags=creationflags,
            close_fds=True,
        )
        return True, f"Çakı v{info.version} kuruluyor ve yeniden başlatılıyor..."
    except Exception as exc:
        return False, f"Güncelleme indirilemedi: {exc}"
