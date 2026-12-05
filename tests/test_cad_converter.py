from pathlib import Path
from unittest.mock import MagicMock, patch

import ezdxf

from caki.config import AppConfig
from caki.converters.base import ConversionRequest
from caki.converters.cad import CadConverter, build_autocad_plot_script
from caki.tools import ToolStatus


def _make_dxf(path: Path) -> Path:
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (100, 0))
    msp.add_line((100, 0), (100, 60))
    msp.add_line((100, 60), (0, 60))
    msp.add_line((0, 60), (0, 0))
    msp.add_circle((50, 30), radius=15)
    doc.saveas(str(path))
    return path


def test_dxf_to_pdf_and_svg_ezdxf_fallback_with_turkish_path(tmp_path: Path):
    dxf = _make_dxf(tmp_path / "Kesit Şema.dxf")
    conv = CadConverter()
    tools = {
        "oda": ToolStatus(False, None),
        "autocad": ToolStatus(False, None),
    }

    res_pdf = conv.convert(ConversionRequest([dxf], "cad_to_pdf", AppConfig(), tools))
    assert res_pdf.success is True
    assert res_pdf.outputs[0].suffix == ".pdf"
    assert res_pdf.outputs[0].stat().st_size > 0

    res_svg = conv.convert(ConversionRequest([dxf], "cad_to_svg", AppConfig(), tools))
    assert res_svg.success is True
    assert res_svg.outputs[0].suffix == ".svg"
    assert "<svg" in res_svg.outputs[0].read_text(encoding="utf-8", errors="ignore")


def test_oda_missing_returns_clear_turkish_error(tmp_path: Path):
    dxf = _make_dxf(tmp_path / "plan.dxf")
    conv = CadConverter()
    tools = {"oda": ToolStatus(False, None)}
    res = conv.convert(ConversionRequest([dxf], "to_dwg", AppConfig(), tools))
    assert res.success is False
    assert "ODA File Converter" in res.message


def test_oda_command_invocation_mocked(tmp_path: Path):
    dxf = _make_dxf(tmp_path / "Kat Planı.dxf")
    conv = CadConverter()
    tools = {"oda": ToolStatus(True, r"C:\ODA\ODAFileConverter.exe")}

    def fake_run(cmd, **kwargs):
        out_dir = Path(cmd[2])
        (out_dir / "Kat Planı.dwg").write_bytes(b"AC1032FAKE")
        m = MagicMock()
        m.returncode = 0
        m.stderr = ""
        return m

    with patch("caki.converters.cad.subprocess.run", side_effect=fake_run) as mock_run:
        res = conv.convert(ConversionRequest([dxf], "to_dwg", AppConfig(dwg_version="ACAD2018"), tools))
        assert res.success is True
        assert res.outputs[0].name == "Kat Planı.dwg"
        called_cmd = mock_run.call_args[0][0]
        assert called_cmd[0] == r"C:\ODA\ODAFileConverter.exe"
        assert called_cmd[3] == "ACAD2018"
        assert called_cmd[4] == "DWG"


def test_autocad_plot_script_preserves_ctb_and_layout(tmp_path: Path):
    dest_pdf = tmp_path / "Pafta 01.pdf"
    script = build_autocad_plot_script(dest_pdf, fmt="pdf")
    assert "-PLOT" in script
    assert "DWG To PDF.pc3" in script
    assert str(dest_pdf) in script
    assert "Y" in script  # plot with plot styles (CTB)
