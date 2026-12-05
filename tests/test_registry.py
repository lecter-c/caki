from pathlib import Path

from caki.config import AppConfig
from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.converters.registry import ConversionRegistry


class DummyImageConverter(Converter):
    category = "image"
    supported_extensions = {".png", ".jpg"}

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts.issubset(self.supported_extensions):
            return []
        actions = [
            ConversionAction("to_psd", "PSD", "image", ".psd", priority=10),
            ConversionAction("to_jpg", "JPG", "image", ".jpg", priority=20),
            ConversionAction("to_webp", "WEBP", "image", ".webp", priority=30),
            ConversionAction("compress_image", "Küçült", "image", ".jpg", priority=40),
            ConversionAction("to_pdf", "Tek PDF" if len(sources) > 1 else "PDF", "image", ".pdf", multi_merge=True, priority=50),
            ConversionAction("to_tiff", "TIFF", "image", ".tiff", priority=60),
            ConversionAction("to_bmp", "BMP", "image", ".bmp", priority=70),
            ConversionAction("to_ico", "ICO", "image", ".ico", priority=80),
            ConversionAction("to_gif", "GIF", "image", ".gif", priority=90),
            ConversionAction("to_tga", "TGA", "image", ".tga", priority=95),
        ]
        return actions

    def convert(self, req: ConversionRequest) -> ConversionResult:
        return ConversionResult(True, [req.sources[0].with_suffix(".psd")], "Tamam")


class DummyPdfConverter(Converter):
    category = "pdf"
    supported_extensions = {".pdf"}

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if exts == {".pdf"}:
            return [ConversionAction("pdf_compress", "Sıkıştır", "pdf", ".pdf", priority=10)]
        if exts.issubset({".pdf", ".jpg", ".png"}) and len(sources) > 1:
            return [ConversionAction("merge_pdf", "Tek PDF Yap", "pdf", ".pdf", multi_merge=True, priority=15)]
        return []

    def convert(self, req: ConversionRequest) -> ConversionResult:
        return ConversionResult(True, [req.sources[0].with_suffix(".pdf")], "Birleştirildi")


def test_wheel_caps_primary_at_7_and_moves_rest_to_overflow():
    reg = ConversionRegistry()
    reg.register(DummyImageConverter())
    plan = reg.plan_wheel([Path("render.png")])
    assert len(plan.primary) == 7
    assert len(plan.overflow) == 3
    assert plan.summary == "render.png"


def test_mixed_file_types_only_expose_common_merge_actions():
    reg = ConversionRegistry()
    reg.register(DummyImageConverter())
    reg.register(DummyPdfConverter())
    plan = reg.plan_wheel([Path("pafta.pdf"), Path("render.jpg")])
    assert [a.id for a in plan.primary] == ["merge_pdf"]
    assert plan.overflow == []
    assert plan.summary == "2 dosya"


def test_favorites_reorder_primary_slices():
    reg = ConversionRegistry()
    reg.register(DummyImageConverter())
    plan = reg.plan_wheel([Path("render.png")], favorites={"image": ["to_ico", "to_tga"]})
    assert plan.primary[0].id == "to_ico"
    assert plan.primary[1].id == "to_tga"


def test_registry_executes_matching_converter():
    reg = ConversionRegistry()
    reg.register(DummyImageConverter())
    req = ConversionRequest([Path("render.png")], "to_psd", AppConfig(), {})
    res = reg.execute(req)
    assert res.success is True
    assert res.outputs == [Path("render.psd")]
