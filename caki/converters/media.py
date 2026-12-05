"""Video and audio converter using FFmpeg."""

from __future__ import annotations

import subprocess
from pathlib import Path

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.paths import unique_output_path

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".gif"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".ogg", ".m4a"}


def _creation_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


class MediaConverter(Converter):
    category = "media"
    supported_extensions = VIDEO_EXTS | AUDIO_EXTS

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts or not exts.issubset(self.supported_extensions):
            return []

        if exts.issubset(VIDEO_EXTS):
            actions = [
                ConversionAction("whatsapp_mp4", "WhatsApp MP4", "media", ".mp4", priority=5, requires_tool="ffmpeg"),
                ConversionAction("to_mp4", "MP4", "media", ".mp4", priority=10, requires_tool="ffmpeg"),
                ConversionAction("to_gif", "GIF", "media", ".gif", priority=15, requires_tool="ffmpeg"),
                ConversionAction("to_mp3", "MP3 (Ses)", "media", ".mp3", priority=20, requires_tool="ffmpeg"),
                ConversionAction("to_webm", "WEBM", "media", ".webm", priority=25, requires_tool="ffmpeg"),
                ConversionAction("to_mov", "MOV", "media", ".mov", priority=30, requires_tool="ffmpeg"),
                ConversionAction("to_mkv", "MKV", "media", ".mkv", priority=35, requires_tool="ffmpeg"),
                ConversionAction("to_avi", "AVI", "media", ".avi", priority=60, requires_tool="ffmpeg"),
                ConversionAction("to_wav", "WAV (Ses)", "media", ".wav", priority=70, requires_tool="ffmpeg"),
            ]
            if len(exts) == 1:
                only = next(iter(exts))
                skip_map = {
                    ".mp4": "to_mp4",
                    ".gif": "to_gif",
                    ".webm": "to_webm",
                    ".mov": "to_mov",
                    ".mkv": "to_mkv",
                    ".avi": "to_avi",
                }
                skip_id = skip_map.get(only)
                actions = [a for a in actions if a.id != skip_id]
            return actions

        if exts.issubset(AUDIO_EXTS):
            actions = [
                ConversionAction("to_mp3", "MP3", "media", ".mp3", priority=10, requires_tool="ffmpeg"),
                ConversionAction("to_wav", "WAV", "media", ".wav", priority=15, requires_tool="ffmpeg"),
                ConversionAction("to_m4a", "M4A", "media", ".m4a", priority=20, requires_tool="ffmpeg"),
                ConversionAction("to_flac", "FLAC", "media", ".flac", priority=25, requires_tool="ffmpeg"),
                ConversionAction("to_ogg", "OGG", "media", ".ogg", priority=30, requires_tool="ffmpeg"),
            ]
            if len(exts) == 1:
                only = next(iter(exts))
                skip_id = f"to_{only.lstrip('.')}"
                actions = [a for a in actions if a.id != skip_id]
            return actions

        return []

    def convert(self, req: ConversionRequest) -> ConversionResult:
        ffmpeg_tool = req.tools.get("ffmpeg")
        if not ffmpeg_tool or not ffmpeg_tool.available or not ffmpeg_tool.path:
            return ConversionResult(
                False,
                [],
                "Video/ses dönüşümü için FFmpeg kurulu olmalıdır. Ayarlar > Harici Araçlar'dan kurabilirsiniz.",
            )

        ffmpeg = ffmpeg_tool.path
        outputs: list[Path] = []

        for src in req.sources:
            cmd, dest = self._build_command(ffmpeg, src, req.action_id, req.config.compression_quality)
            if cmd is None or dest is None:
                return ConversionResult(False, outputs, f"Bilinmeyen medya işlemi: {req.action_id}")

            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_creation_flags(),
            )
            if proc.returncode != 0 or not dest.exists():
                dest.unlink(missing_ok=True)
                err_tail = (proc.stderr or "").strip().splitlines()[-3:]
                return ConversionResult(
                    False,
                    outputs,
                    f"FFmpeg hatası ({src.name}): {' | '.join(err_tail)}",
                )
            outputs.append(dest)

        return ConversionResult(True, outputs, f"{len(outputs)} medya dosyası dönüştürüldü.")

    def _build_command(
        self, ffmpeg: str, src: Path, action_id: str, quality: str
    ) -> tuple[list[str] | None, Path | None]:
        base = [ffmpeg, "-nostdin", "-y", "-i", str(src)]
        even_vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        if action_id == "whatsapp_mp4":
            crf = {"high": "24", "balanced": "28", "small": "32"}.get(quality, "28")
            dest = unique_output_path(src, ".mp4", suffix="_whatsapp")
            cmd = base + [
                "-vf",
                "scale='min(1280,trunc(iw/2)*2)':-2",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "fast",
                "-crf",
                crf,
                "-movflags",
                "+faststart",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                str(dest),
            ]
            return cmd, dest

        if action_id == "to_mp4":
            dest = unique_output_path(src, ".mp4")
            return base + ["-vf", even_vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-c:a", "aac", str(dest)], dest
        if action_id == "to_mov":
            dest = unique_output_path(src, ".mov")
            return base + ["-vf", even_vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dest)], dest
        if action_id == "to_mkv":
            dest = unique_output_path(src, ".mkv")
            return base + ["-vf", even_vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dest)], dest
        if action_id == "to_webm":
            dest = unique_output_path(src, ".webm")
            return base + ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-c:a", "libopus", str(dest)], dest
        if action_id == "to_avi":
            dest = unique_output_path(src, ".avi")
            return base + ["-c:v", "mpeg4", "-q:v", "5", "-c:a", "mp3", str(dest)], dest
        if action_id == "to_gif":
            dest = unique_output_path(src, ".gif")
            return base + [
                "-vf",
                "fps=12,scale='min(720,iw)':-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
                str(dest),
            ], dest
        if action_id == "to_mp3":
            dest = unique_output_path(src, ".mp3")
            return base + ["-vn", "-c:a", "libmp3lame", "-q:a", "2", str(dest)], dest
        if action_id == "to_wav":
            dest = unique_output_path(src, ".wav")
            return base + ["-vn", "-c:a", "pcm_s16le", str(dest)], dest
        if action_id == "to_flac":
            dest = unique_output_path(src, ".flac")
            return base + ["-vn", "-c:a", "flac", str(dest)], dest
        if action_id == "to_ogg":
            dest = unique_output_path(src, ".ogg")
            return base + ["-vn", "-c:a", "libvorbis", "-q:a", "5", str(dest)], dest
        if action_id == "to_m4a":
            dest = unique_output_path(src, ".m4a")
            return base + ["-vn", "-c:a", "aac", "-b:a", "192k", str(dest)], dest

        return None, None
