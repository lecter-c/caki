from pathlib import Path

import pymupdf
from PIL import Image

from caki.config import AppConfig
from caki.converters.base import ConversionRequest
from caki.converters.image import ImageConverter


def _make_image(path: Path, size: tuple[int, int] = (120, 80), color=(40, 120, 200)) -> Path:
    img = Image.new("RGB", size, color=color)
    img.save(path)
    return path


def test_jpg_to_psd_and_psd_back_to_png(tmp_path: Path):
    conv = ImageConverter()
    jpg = _make_image(tmp_path / "Cephe Render.jpg", size=(160, 100))

    res_psd = conv.convert(ConversionRequest([jpg], "to_psd", AppConfig(), {}))
    assert res_psd.success is True
    assert len(res_psd.outputs) == 1
    psd_path = res_psd.outputs[0]
    assert psd_path.suffix == ".psd"
    assert psd_path.read_bytes()[:4] == b"8BPS"

    res_png = conv.convert(ConversionRequest([psd_path], "to_png", AppConfig(), {}))
    assert res_png.success is True
    png_path = res_png.outputs[0]
    assert png_path.suffix == ".png"
    with Image.open(png_path) as out_img:
        assert out_img.size == (160, 100)


def test_compress_heavy_png_to_light_jpg(tmp_path: Path):
    conv = ImageConverter()
    png = _make_image(tmp_path / "4K Render.png", size=(2400, 1600))
    res = conv.convert(ConversionRequest([png], "compress_image", AppConfig(), {}))
    assert res.success is True
    out = res.outputs[0]
    assert out.suffix == ".jpg"
    with Image.open(out) as img:
        assert max(img.size) <= 1920


def test_multi_images_merge_to_single_pdf(tmp_path: Path):
    conv = ImageConverter()
    imgs = [
        _make_image(tmp_path / f"render_{i}.png", size=(300, 200), color=(i * 60, 100, 150))
        for i in range(3)
    ]
    res = conv.convert(ConversionRequest(imgs, "to_pdf", AppConfig(), {}))
    assert res.success is True
    assert len(res.outputs) == 1
    pdf_path = res.outputs[0]
    assert pdf_path.suffix == ".pdf"
    with pymupdf.open(pdf_path) as doc:
        assert doc.page_count == 3
