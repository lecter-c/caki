import subprocess
from pathlib import Path

import trimesh

from caki.config import AppConfig
from caki.converters.base import ConversionRequest
from caki.converters.media import MediaConverter
from caki.converters.mesh3d import Mesh3DConverter
from caki.tools import ToolStatus, detect_external_tools


def test_media_converter_missing_ffmpeg_returns_turkish_error(tmp_path: Path):
    conv = MediaConverter()
    fake_mp4 = tmp_path / "walkthrough.mp4"
    fake_mp4.write_bytes(b"0000")
    tools = {"ffmpeg": ToolStatus(False, None, "FFmpeg")}
    res = conv.convert(ConversionRequest([fake_mp4], "whatsapp_mp4", AppConfig(), tools))
    assert res.success is False
    assert "FFmpeg" in res.message


def test_whatsapp_mp4_end_to_end_with_local_ffmpeg(tmp_path: Path):
    tools = detect_external_tools()
    ffmpeg = tools["ffmpeg"]
    assert ffmpeg.available and ffmpeg.path

    src = tmp_path / "D5 Render Şantiye.mkv"
    subprocess.run(
        [
            ffmpeg.path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=320x240:rate=15",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-shortest",
            str(src),
        ],
        check=True,
        capture_output=True,
    )

    conv = MediaConverter()
    res = conv.convert(ConversionRequest([src], "whatsapp_mp4", AppConfig(), tools))
    assert res.success is True
    assert len(res.outputs) == 1
    out = res.outputs[0]
    assert out.suffix == ".mp4"
    assert out.stat().st_size > 0


def test_mesh3d_obj_to_stl_and_glb(tmp_path: Path):
    cube = trimesh.creation.box(extents=[2.0, 3.0, 4.0])
    obj_path = tmp_path / "Mobilya Masa.obj"
    cube.export(str(obj_path))

    conv = Mesh3DConverter()
    res_stl = conv.convert(ConversionRequest([obj_path], "to_stl", AppConfig(), {}))
    assert res_stl.success is True
    assert res_stl.outputs[0].suffix == ".stl"
    loaded_stl = trimesh.load(str(res_stl.outputs[0]))
    assert loaded_stl is not None

    res_glb = conv.convert(ConversionRequest([obj_path], "to_glb", AppConfig(), {}))
    assert res_glb.success is True
    assert res_glb.outputs[0].suffix == ".glb"
    loaded_glb = trimesh.load(str(res_glb.outputs[0]))
    assert loaded_glb is not None
