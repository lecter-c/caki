import subprocess
import threading
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import ezdxf
import trimesh
from PIL import Image

from caki.config import AppConfig
from caki.converters.base import ConversionRequest
from caki.converters.cad import CadConverter, build_autocad_plot_script
from caki.converters.image import ImageConverter
from caki.converters.media import MediaConverter
from caki.converters.mesh3d import Mesh3DConverter
from caki.converters.pdf_doc import PdfDocConverter
from caki.ipc import SingleInstanceIPC
from caki.platform.hotkey import _user32
from caki.tools import ToolStatus, detect_external_tools


def test_ipc_burst_reliable_across_repeated_rounds(qtbot, tmp_path: Path):
    for round_idx in range(3):
        pipe_name = f"caki_stress_{uuid.uuid4().hex[:8]}"
        server = SingleInstanceIPC(server_name=pipe_name, debounce_ms=150)
        assert server.start_server() is True
        received: list[list[Path]] = []
        server.files_received.connect(lambda paths: received.append(paths))
        try:
            files = [tmp_path / f"R{round_idx}_Kat Planı {i}.dxf" for i in range(6)]
            for f in files:
                f.write_text("x", encoding="utf-8")
            results: list[bool] = []
            threads = [
                threading.Thread(
                    target=lambda p=str(f): results.append(
                        SingleInstanceIPC.try_send_to_running([p], server_name=pipe_name)
                    )
                )
                for f in files
            ]
            for t in threads:
                t.start()
            qtbot.waitUntil(lambda: all(not t.is_alive() for t in threads), timeout=3000)
            assert results == [True] * 6
            qtbot.waitUntil(lambda: len(received) == 1, timeout=2000)
            qtbot.wait(220)
            assert len(received) == 1
            assert sorted(p.name for p in received[0]) == sorted(f.name for f in files)
        finally:
            server.close()


def test_autocad_plot_script_quotes_paths_with_spaces(tmp_path: Path):
    dest = tmp_path / "İzmir Villa" / "Kat Planı (Son).pdf"
    script = build_autocad_plot_script(dest, fmt="pdf")
    assert f'"{dest}"' in script


def test_libreoffice_does_not_overwrite_existing_pdf(tmp_path: Path):
    docx = tmp_path / "Rapor.docx"
    docx.write_bytes(b"fake docx")
    existing_pdf = tmp_path / "Rapor.pdf"
    existing_pdf.write_bytes(b"ORIGINAL_PDF_CONTENT")

    def fake_lo(cmd, **kwargs):
        outdir = Path(cmd[cmd.index("--outdir") + 1])
        assert outdir != tmp_path, "LibreOffice must not write directly into source folder!"
        (outdir / "Rapor.pdf").write_bytes(b"%PDF-1.4 NEW")
        m = MagicMock()
        m.returncode = 0
        m.stderr = ""
        return m

    conv = PdfDocConverter()
    tools = {"libreoffice": ToolStatus(True, r"C:\LO\soffice.exe"), "word": ToolStatus(False, None)}
    with patch("caki.converters.pdf_doc.subprocess.run", side_effect=fake_lo):
        res = conv.convert(ConversionRequest([docx], "doc_to_pdf", AppConfig(), tools))
        assert res.success is True
        assert existing_pdf.read_bytes() == b"ORIGINAL_PDF_CONTENT"
        assert res.outputs[0] == tmp_path / "Rapor_1.pdf"


def test_win32_call_next_hook_accepts_64bit_lparam():
    assert _user32.CallNextHookEx.argtypes is not None
    # Verify 64-bit pointer value does not raise ctypes.ArgumentError / OverflowError
    _user32.CallNextHookEx(None, 0, 0x0100, 0x0000009A12345678)


def test_oda_converter_handles_brackets_in_filename_and_uses_wildcard(tmp_path: Path):
    dxf = tmp_path / "Kat Planı [Rev2].dxf"
    doc = ezdxf.new("R2010")
    doc.modelspace().add_line((0, 0), (10, 10))
    doc.saveas(str(dxf))

    def fake_oda(cmd, **kwargs):
        assert kwargs.get("timeout") is not None
        assert cmd[7] == "*.dxf"
        in_dir = Path(cmd[1])
        out_dir = Path(cmd[2])
        staged_files = list(in_dir.glob("*.dxf"))
        assert len(staged_files) == 1
        (out_dir / f"{staged_files[0].stem}.dwg").write_bytes(b"AC1032OK")
        m = MagicMock()
        m.returncode = 0
        m.stderr = ""
        return m

    conv = CadConverter()
    tools = {"oda": ToolStatus(True, r"C:\ODA\ODAFileConverter.exe")}
    with patch("caki.converters.cad.subprocess.run", side_effect=fake_oda):
        res = conv.convert(ConversionRequest([dxf], "to_dwg", AppConfig(), tools))
        assert res.success is True
        assert res.outputs[0] == tmp_path / "Kat Planı [Rev2].dwg"


def test_mesh3d_dae_roundtrip(tmp_path: Path):
    cube = trimesh.creation.box(extents=[1.0, 2.0, 3.0])
    obj = tmp_path / "koltuk.obj"
    cube.export(str(obj))
    conv = Mesh3DConverter()
    res = conv.convert(ConversionRequest([obj], "to_dae", AppConfig(), {}))
    assert res.success is True
    assert res.outputs[0].suffix == ".dae"
    assert res.outputs[0].stat().st_size > 0


def test_cmyk_jpg_converts_cleanly_to_png(tmp_path: Path):
    cmyk_jpg = tmp_path / "baski_pafta.jpg"
    Image.new("CMYK", (80, 60), color=(20, 40, 60, 10)).save(cmyk_jpg, format="JPEG")
    conv = ImageConverter()
    res = conv.convert(ConversionRequest([cmyk_jpg], "to_png", AppConfig(), {}))
    assert res.success is True
    with Image.open(res.outputs[0]) as out:
        assert out.mode in ("RGB", "RGBA")


def test_ffmpeg_odd_width_whatsapp_mp4_and_nostdin(tmp_path: Path):
    tools = detect_external_tools()
    ffmpeg = tools["ffmpeg"]
    assert ffmpeg.available and ffmpeg.path

    src = tmp_path / "odd_capture.mkv"
    subprocess.run(
        [
            ffmpeg.path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=319x241:rate=10",
            "-c:v",
            "mpeg4",
            str(src),
        ],
        check=True,
        capture_output=True,
    )
    conv = MediaConverter()
    cmd, _ = conv._build_command(ffmpeg.path, src, "whatsapp_mp4", "balanced")
    assert cmd is not None and "-nostdin" in cmd

    res = conv.convert(ConversionRequest([src], "whatsapp_mp4", AppConfig(), tools))
    assert res.success is True
    assert res.outputs[0].stat().st_size > 0
