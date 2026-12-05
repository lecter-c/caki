from pathlib import Path

import pymupdf
from PIL import Image

from caki.config import AppConfig
from caki.converters.base import ConversionRequest
from caki.converters.pdf_doc import PdfDocConverter


def _make_pdf(path: Path, pages: int = 3) -> Path:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=400, height=300)
        page.insert_text((40, 60), f"Pafta Sayfa {i + 1} - Mimari Plan", fontsize=14)
    doc.save(str(path))
    doc.close()
    return path


def test_pdf_to_png_writes_into_sayfalar_subfolder(tmp_path: Path):
    conv = PdfDocConverter()
    pdf = _make_pdf(tmp_path / "Ruhsat Paftası.pdf", pages=3)
    res = conv.convert(ConversionRequest([pdf], "pdf_to_png", AppConfig(), {}))
    assert res.success is True
    assert res.output_dir == tmp_path / "Ruhsat Paftası_sayfalar"
    assert len(res.outputs) == 3
    assert all(p.parent == res.output_dir and p.suffix == ".png" for p in res.outputs)


def test_pdf_split_writes_individual_pdfs_into_subfolder(tmp_path: Path):
    conv = PdfDocConverter()
    pdf = _make_pdf(tmp_path / "Sunum.pdf", pages=3)
    res = conv.convert(ConversionRequest([pdf], "pdf_split", AppConfig(), {}))
    assert res.success is True
    assert res.output_dir == tmp_path / "Sunum_sayfalar"
    assert len(res.outputs) == 3
    for out in res.outputs:
        with pymupdf.open(str(out)) as d:
            assert d.page_count == 1


def test_pdf_merge_combines_multiple_pdfs_and_images(tmp_path: Path):
    conv = PdfDocConverter()
    p1 = _make_pdf(tmp_path / "a.pdf", pages=2)
    p2 = _make_pdf(tmp_path / "b.pdf", pages=2)
    img_path = tmp_path / "kapak.png"
    Image.new("RGB", (200, 150), color=(20, 80, 120)).save(img_path)

    res = conv.convert(ConversionRequest([p1, p2, img_path], "pdf_merge", AppConfig(), {}))
    assert res.success is True
    assert len(res.outputs) == 1
    with pymupdf.open(str(res.outputs[0])) as merged:
        assert merged.page_count == 5


def test_pdf_compress_produces_valid_pdf(tmp_path: Path):
    conv = PdfDocConverter()
    pdf = _make_pdf(tmp_path / "Agir_Pafta.pdf", pages=2)
    res = conv.convert(ConversionRequest([pdf], "pdf_compress", AppConfig(), {}))
    assert res.success is True
    assert res.outputs[0].exists()
    with pymupdf.open(str(res.outputs[0])) as doc:
        assert doc.page_count == 2


def test_markdown_to_pdf_offline(tmp_path: Path):
    conv = PdfDocConverter()
    md = tmp_path / "Notlar.md"
    md.write_text("# Mimari Rapor\n\nİstanbul proje özeti ve **önemli** notlar.", encoding="utf-8")
    res = conv.convert(ConversionRequest([md], "doc_to_pdf", AppConfig(), {}))
    assert res.success is True
    assert res.outputs[0].suffix == ".pdf"
    with pymupdf.open(str(res.outputs[0])) as doc:
        assert doc.page_count >= 1
