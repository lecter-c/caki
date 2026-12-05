"""Image & Photoshop (PSD) converter using Pillow, pillow-heif, psd-tools, pytoshop, and PyMuPDF."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageOps

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.paths import unique_output_path

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass


IMAGE_EXTS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".tiff",
    ".tif",
    ".bmp",
    ".heic",
    ".ico",
    ".psd",
}


def _open_image(path: Path) -> Image.Image:
    if path.suffix.lower() == ".psd":
        from psd_tools import PSDImage

        psd = PSDImage.open(str(path))
        comp = psd.composite()
        if comp is None:
            raise ValueError("PSD dosyası okunamadı.")
        return comp.copy()
    with Image.open(path) as img:
        return ImageOps.exif_transpose(img).copy()


def _save_as_psd(img: Image.Image, dest: Path) -> None:
    import pytoshop
    from pytoshop.enums import ChannelId, ColorMode, Compression
    from pytoshop.user import nested_layers

    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8)
    # Build single Background/Layer 0 with R, G, B, A channels
    layer = nested_layers.Image(
        name="Katman 1",
        visible=True,
        opacity=255,
        top=0,
        left=0,
        bottom=rgba.height,
        right=rgba.width,
        channels={
            ChannelId.red: arr[:, :, 0],
            ChannelId.green: arr[:, :, 1],
            ChannelId.blue: arr[:, :, 2],
            ChannelId.transparency: arr[:, :, 3],
        },
    )
    psd = nested_layers.nested_layers_to_psd(
        [layer],
        color_mode=ColorMode.rgb,
        size=(rgba.width, rgba.height),
        compression=Compression.raw,
    )
    with dest.open("wb") as fh:
        psd.write(fh)


def _normalize_for_raster(img: Image.Image) -> Image.Image:
    if img.mode in ("RGB", "RGBA", "L", "LA", "P"):
        return img
    return img.convert("RGBA" if "A" in img.getbands() else "RGB")


def _save_raster(img: Image.Image, dest: Path, fmt: str, quality: int = 92) -> None:
    if fmt == "JPEG":
        rgb = img.convert("RGB")
        rgb.save(dest, format="JPEG", quality=quality, optimize=True)
    elif fmt == "WEBP":
        _normalize_for_raster(img).save(dest, format="WEBP", quality=quality, method=4)
    elif fmt == "ICO":
        icon_img = img.convert("RGBA")
        icon_img.save(dest, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
    elif fmt == "BMP":
        img.convert("RGB").save(dest, format="BMP")
    else:
        _normalize_for_raster(img).save(dest, format=fmt)


class ImageConverter(Converter):
    category = "image"
    supported_extensions = IMAGE_EXTS

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts or not exts.issubset(self.supported_extensions):
            return []
        multi = len(sources) > 1
        actions = [
            ConversionAction("to_psd", "PSD", "image", ".psd", priority=10),
            ConversionAction("to_png", "PNG", "image", ".png", priority=15),
            ConversionAction("to_jpg", "JPG", "image", ".jpg", priority=20),
            ConversionAction("to_webp", "WEBP", "image", ".webp", priority=25),
            ConversionAction("compress_image", "Küçült", "image", ".jpg", priority=30),
            ConversionAction(
                "to_pdf",
                "Tek PDF" if multi else "PDF",
                "image",
                ".pdf",
                multi_merge=True,
                priority=35,
            ),
            ConversionAction("to_tiff", "TIFF", "image", ".tiff", priority=60),
            ConversionAction("to_bmp", "BMP", "image", ".bmp", priority=70),
            ConversionAction("to_ico", "ICO", "image", ".ico", priority=80),
        ]
        # Avoid offering redundant same-format conversion for a single file
        if len(exts) == 1:
            only = next(iter(exts))
            skip_map = {
                ".psd": "to_psd",
                ".png": "to_png",
                ".jpg": "to_jpg",
                ".jpeg": "to_jpg",
                ".webp": "to_webp",
                ".tiff": "to_tiff",
                ".tif": "to_tiff",
                ".bmp": "to_bmp",
                ".ico": "to_ico",
            }
            skip_id = skip_map.get(only)
            actions = [a for a in actions if a.id != skip_id]
        return actions

    def convert(self, req: ConversionRequest) -> ConversionResult:
        action = req.action_id
        if action == "to_pdf":
            return self._images_to_pdf(req.sources)

        outputs: list[Path] = []
        quality_map = {"high": 92, "balanced": 82, "small": 68}
        comp_q = quality_map.get(req.config.compression_quality, 82)

        for src in req.sources:
            img = _open_image(src)
            if action == "to_psd":
                dest = unique_output_path(src, ".psd")
                _save_as_psd(img, dest)
            elif action == "compress_image":
                dest = unique_output_path(src, ".jpg", suffix="_kucuk")
                work = img.convert("RGB")
                if max(work.size) > 1920:
                    work.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                _save_raster(work, dest, "JPEG", quality=comp_q)
            else:
                fmt_map = {
                    "to_png": (".png", "PNG"),
                    "to_jpg": (".jpg", "JPEG"),
                    "to_webp": (".webp", "WEBP"),
                    "to_tiff": (".tiff", "TIFF"),
                    "to_bmp": (".bmp", "BMP"),
                    "to_ico": (".ico", "ICO"),
                }
                if action not in fmt_map:
                    return ConversionResult(False, [], f"Bilinmeyen görsel işlemi: {action}")
                ext, pil_fmt = fmt_map[action]
                dest = unique_output_path(src, ext)
                _save_raster(img, dest, pil_fmt)
            outputs.append(dest)

        return ConversionResult(
            True,
            outputs,
            f"{len(outputs)} görsel dönüştürüldü.",
        )

    def _images_to_pdf(self, sources: list[Path]) -> ConversionResult:
        dest = unique_output_path(
            sources[0],
            ".pdf",
            suffix="_birlesik" if len(sources) > 1 else "",
        )
        doc = pymupdf.open()
        try:
            for src in sources:
                img = _open_image(src).convert("RGB")
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=92)
                page = doc.new_page(width=img.width, height=img.height)
                page.insert_image(page.rect, stream=buf.getvalue())
            doc.save(str(dest), deflate=True)
        finally:
            doc.close()
        return ConversionResult(True, [dest], f"PDF oluşturuldu: {dest.name}")
