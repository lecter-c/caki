"""PDF and Document converter using PyMuPDF, markdown, python-docx, and Word/LibreOffice."""

from __future__ import annotations

import html
import io
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import markdown as md_lib
import pymupdf
from PIL import Image, ImageOps

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.paths import unique_output_dir, unique_output_path

PDF_EXTS = {".pdf"}
OFFICE_EXTS = {".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt"}
TEXT_EXTS = {".txt", ".md", ".html", ".htm"}
MERGEABLE_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp"}
_OFFICE_LOCK = threading.Lock()


def _creation_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


class PdfDocConverter(Converter):
    category = "pdf"
    supported_extensions = PDF_EXTS | OFFICE_EXTS | TEXT_EXTS

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts:
            return []

        # Mixed PDF + images selection -> offer Tek PDF Yap
        if len(sources) > 1 and ".pdf" in exts and exts.issubset(PDF_EXTS | MERGEABLE_IMAGE_EXTS):
            if exts != PDF_EXTS:
                return [
                    ConversionAction(
                        "pdf_merge", "Tek PDF Yap", "pdf", ".pdf", multi_merge=True, priority=15
                    )
                ]

        if exts == PDF_EXTS:
            actions = [
                ConversionAction("pdf_compress", "Sıkıştır", "pdf", ".pdf", priority=10),
                ConversionAction("pdf_to_png", "PNG", "pdf", ".png", priority=15),
                ConversionAction("pdf_to_jpg", "JPG", "pdf", ".jpg", priority=20),
                ConversionAction("pdf_split", "Sayfa Ayır", "pdf", ".pdf", priority=25),
                ConversionAction("pdf_to_txt", "TXT", "pdf", ".txt", priority=40),
                ConversionAction("pdf_to_svg", "SVG", "pdf", ".svg", priority=45),
            ]
            if len(sources) > 1:
                actions.insert(
                    0,
                    ConversionAction(
                        "pdf_merge", "Tek PDF Yap", "pdf", ".pdf", multi_merge=True, priority=5
                    ),
                )
            return actions

        if exts.issubset(OFFICE_EXTS):
            actions = [ConversionAction("doc_to_pdf", "PDF", "pdf", ".pdf", priority=10)]
            if exts == {".docx"}:
                actions.append(ConversionAction("doc_to_txt", "TXT", "pdf", ".txt", priority=25))
            return actions

        if exts.issubset(TEXT_EXTS):
            actions = [ConversionAction("doc_to_pdf", "PDF", "pdf", ".pdf", priority=10)]
            if ".md" in exts:
                actions.append(ConversionAction("md_to_html", "HTML", "pdf", ".html", priority=20))
            if ".html" in exts or ".htm" in exts:
                actions.append(ConversionAction("doc_to_txt", "TXT", "pdf", ".txt", priority=25))
            return actions

        return []

    def convert(self, req: ConversionRequest) -> ConversionResult:
        act = req.action_id
        if act == "pdf_merge":
            return self._merge_pdf(req.sources)
        if act == "pdf_compress":
            return self._compress_pdfs(req.sources, req.config.compression_quality)
        if act in ("pdf_to_png", "pdf_to_jpg"):
            fmt = "png" if act == "pdf_to_png" else "jpg"
            return self._pdf_to_images(req.sources, fmt)
        if act == "pdf_split":
            return self._pdf_split(req.sources)
        if act == "pdf_to_txt":
            return self._pdf_to_txt(req.sources)
        if act == "pdf_to_svg":
            return self._pdf_to_svg(req.sources)
        if act == "doc_to_pdf":
            return self._docs_to_pdf(req)
        if act == "md_to_html":
            return self._md_to_html(req.sources)
        if act == "doc_to_txt":
            return self._doc_to_txt(req.sources)
        return ConversionResult(False, [], f"Bilinmeyen belge işlemi: {act}")

    def _merge_pdf(self, sources: list[Path]) -> ConversionResult:
        dest = unique_output_path(sources[0], ".pdf", suffix="_birlesik")
        merged = pymupdf.open()
        try:
            for src in sources:
                ext = src.suffix.lower()
                if ext == ".pdf":
                    with pymupdf.open(str(src)) as part:
                        merged.insert_pdf(part)
                else:
                    with Image.open(src) as im:
                        rgb = ImageOps.exif_transpose(im).convert("RGB")
                        buf = io.BytesIO()
                        rgb.save(buf, format="JPEG", quality=92)
                        page = merged.new_page(width=rgb.width, height=rgb.height)
                        page.insert_image(page.rect, stream=buf.getvalue())
            merged.save(str(dest), deflate=True)
        finally:
            merged.close()
        return ConversionResult(True, [dest], f"Tek PDF oluşturuldu: {dest.name}")

    def _compress_pdfs(self, sources: list[Path], quality_preset: str) -> ConversionResult:
        dpi_map = {"high": 200, "balanced": 150, "small": 110}
        jpg_q_map = {"high": 85, "balanced": 72, "small": 55}
        dpi = dpi_map.get(quality_preset, 150)
        jpg_q = jpg_q_map.get(quality_preset, 72)

        outputs: list[Path] = []
        for src in sources:
            dest = unique_output_path(src, ".pdf", suffix="_kucuk")
            with pymupdf.open(str(src)) as doc:
                try:
                    doc.rewrite_images(dpi_threshold=dpi + 30, dpi_target=dpi, quality=jpg_q)
                except Exception:
                    pass
                doc.save(str(dest), garbage=4, deflate=True, clean=True)
            outputs.append(dest)
        return ConversionResult(True, outputs, f"{len(outputs)} PDF sıkıştırıldı.")

    def _pdf_to_images(self, sources: list[Path], fmt: str) -> ConversionResult:
        outputs: list[Path] = []
        last_dir: Path | None = None
        for src in sources:
            with pymupdf.open(str(src)) as doc:
                if doc.page_count == 1:
                    dest = unique_output_path(src, f".{fmt}")
                    pix = doc[0].get_pixmap(dpi=200)
                    if fmt == "jpg":
                        Image.frombytes("RGB", [pix.width, pix.height], pix.samples).save(
                            dest, format="JPEG", quality=90
                        )
                    else:
                        pix.save(str(dest))
                    outputs.append(dest)
                else:
                    out_dir = unique_output_dir(src, "_sayfalar")
                    out_dir.mkdir(parents=True, exist_ok=True)
                    last_dir = out_dir
                    for idx, page in enumerate(doc, start=1):
                        pix = page.get_pixmap(dpi=200)
                        dest = out_dir / f"{src.stem}_sayfa_{idx:03d}.{fmt}"
                        if fmt == "jpg":
                            Image.frombytes("RGB", [pix.width, pix.height], pix.samples).save(
                                dest, format="JPEG", quality=90
                            )
                        else:
                            pix.save(str(dest))
                        outputs.append(dest)
        return ConversionResult(
            True,
            outputs,
            f"{len(outputs)} sayfa {fmt.upper()} olarak kaydedildi.",
            output_dir=last_dir,
        )

    def _pdf_split(self, sources: list[Path]) -> ConversionResult:
        outputs: list[Path] = []
        last_dir: Path | None = None
        for src in sources:
            out_dir = unique_output_dir(src, "_sayfalar")
            out_dir.mkdir(parents=True, exist_ok=True)
            last_dir = out_dir
            with pymupdf.open(str(src)) as doc:
                for idx in range(doc.page_count):
                    single = pymupdf.open()
                    single.insert_pdf(doc, from_page=idx, to_page=idx)
                    dest = out_dir / f"{src.stem}_sayfa_{idx + 1:03d}.pdf"
                    single.save(str(dest), deflate=True)
                    single.close()
                    outputs.append(dest)
        return ConversionResult(
            True,
            outputs,
            f"{len(outputs)} PDF sayfası ayrıldı.",
            output_dir=last_dir,
        )

    def _pdf_to_txt(self, sources: list[Path]) -> ConversionResult:
        outputs: list[Path] = []
        for src in sources:
            dest = unique_output_path(src, ".txt")
            with pymupdf.open(str(src)) as doc:
                text = "\n\n".join(page.get_text("text") for page in doc)
            dest.write_text(text, encoding="utf-8")
            outputs.append(dest)
        return ConversionResult(True, outputs, f"{len(outputs)} TXT dosyası oluşturuldu.")

    def _pdf_to_svg(self, sources: list[Path]) -> ConversionResult:
        outputs: list[Path] = []
        last_dir: Path | None = None
        for src in sources:
            with pymupdf.open(str(src)) as doc:
                if doc.page_count == 1:
                    dest = unique_output_path(src, ".svg")
                    dest.write_text(doc[0].get_svg_image(), encoding="utf-8")
                    outputs.append(dest)
                else:
                    out_dir = unique_output_dir(src, "_sayfalar")
                    out_dir.mkdir(parents=True, exist_ok=True)
                    last_dir = out_dir
                    for idx, page in enumerate(doc, start=1):
                        dest = out_dir / f"{src.stem}_sayfa_{idx:03d}.svg"
                        dest.write_text(page.get_svg_image(), encoding="utf-8")
                        outputs.append(dest)
        return ConversionResult(
            True, outputs, f"{len(outputs)} SVG oluşturuldu.", output_dir=last_dir
        )

    def _html_to_pdf(self, html_body: str, dest: Path) -> None:
        story = pymupdf.Story(html=html_body)
        writer = pymupdf.DocumentWriter(str(dest))
        mediabox = pymupdf.paper_rect("a4")
        where = mediabox + (48, 48, -48, -48)
        more = True
        while more:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(dev)
            writer.end_page()
        writer.close()

    def _docs_to_pdf(self, req: ConversionRequest) -> ConversionResult:
        outputs: list[Path] = []
        for src in req.sources:
            ext = src.suffix.lower()
            dest = unique_output_path(src, ".pdf")
            if ext in TEXT_EXTS:
                raw = src.read_text(encoding="utf-8", errors="replace")
                if ext == ".md":
                    body = md_lib.markdown(raw, extensions=["tables", "fenced_code"])
                    html_doc = f"<html><body style='font-family:sans-serif;font-size:11pt'>{body}</body></html>"
                elif ext == ".txt":
                    escaped = html.escape(raw)
                    html_doc = f"<html><body><pre style='font-family:monospace;font-size:10pt;white-space:pre-wrap'>{escaped}</pre></body></html>"
                else:
                    html_doc = raw
                self._html_to_pdf(html_doc, dest)
                outputs.append(dest)
            elif ext in OFFICE_EXTS:
                ok, err = self._office_to_pdf(src, dest, req)
                if not ok:
                    return ConversionResult(False, outputs, err)
                outputs.append(dest)
        return ConversionResult(True, outputs, f"{len(outputs)} PDF oluşturuldu.")

    def _office_to_pdf(self, src: Path, dest: Path, req: ConversionRequest) -> tuple[bool, str]:
        with _OFFICE_LOCK:
            lo = req.tools.get("libreoffice")
            if lo and lo.available and lo.path:
                with tempfile.TemporaryDirectory(prefix="caki_lo_") as tmp:
                    tmp_out = Path(tmp) / "out"
                    tmp_prof = Path(tmp) / "profile"
                    tmp_out.mkdir()
                    tmp_prof.mkdir()
                    proc = subprocess.run(
                        [
                            lo.path,
                            "--headless",
                            f"-env:UserInstallation={tmp_prof.as_uri()}",
                            "--convert-to",
                            "pdf",
                            "--outdir",
                            str(tmp_out),
                            str(src),
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        creationflags=_creation_flags(),
                        timeout=120,
                    )
                    generated = tmp_out / f"{src.stem}.pdf"
                    if proc.returncode == 0 and generated.exists():
                        shutil.move(str(generated), str(dest))
                        return True, ""
                    return False, f"LibreOffice hatası: {proc.stderr.strip()}"

            word = req.tools.get("word")
            if src.suffix.lower() in (".docx", ".doc") and word and word.available:
                import pythoncom
                import win32com.client

                com_inited = False
                app = None
                doc = None
                try:
                    try:
                        pythoncom.CoInitialize()
                        com_inited = True
                    except Exception:
                        pass
                    app = win32com.client.Dispatch("Word.Application")
                    app.Visible = False
                    app.DisplayAlerts = 0
                    doc = app.Documents.Open(str(src.resolve()), ReadOnly=True)
                    doc.SaveAs(str(dest.resolve()), FileFormat=17)  # wdFormatPDF
                    return True, ""
                except Exception as exc:
                    return False, f"Word PDF dönüşüm hatası: {exc}"
                finally:
                    if doc is not None:
                        try:
                            doc.Close(False)
                        except Exception:
                            pass
                    if app is not None:
                        try:
                            app.Quit()
                        except Exception:
                            pass
                    if com_inited:
                        pythoncom.CoUninitialize()

        return (
            False,
            "Office → PDF dönüşümü için LibreOffice veya Microsoft Word kurulu olmalıdır. "
            "Ayarlar > Harici Araçlar bölümünden LibreOffice kurabilirsiniz.",
        )

    def _md_to_html(self, sources: list[Path]) -> ConversionResult:
        outputs: list[Path] = []
        for src in sources:
            dest = unique_output_path(src, ".html")
            body = md_lib.markdown(
                src.read_text(encoding="utf-8", errors="replace"),
                extensions=["tables", "fenced_code"],
            )
            dest.write_text(
                f"<!doctype html><html><meta charset='utf-8'><body>{body}</body></html>",
                encoding="utf-8",
            )
            outputs.append(dest)
        return ConversionResult(True, outputs, f"{len(outputs)} HTML dosyası oluşturuldu.")

    def _doc_to_txt(self, sources: list[Path]) -> ConversionResult:
        outputs: list[Path] = []
        for src in sources:
            dest = unique_output_path(src, ".txt")
            if src.suffix.lower() == ".docx":
                from docx import Document

                d = Document(str(src))
                text = "\n".join(p.text for p in d.paragraphs)
            else:
                text = src.read_text(encoding="utf-8", errors="replace")
            dest.write_text(text, encoding="utf-8")
            outputs.append(dest)
        return ConversionResult(True, outputs, f"{len(outputs)} TXT dosyası oluşturuldu.")
