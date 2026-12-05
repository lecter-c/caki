from pathlib import Path

from caki.config import AppConfig, HistoryEntry, load_config, save_config
from caki.paths import unique_output_dir, unique_output_path
from caki.tools import detect_external_tools


def test_unique_output_path_avoids_overwrite_and_preserves_turkish(tmp_path: Path):
    src = tmp_path / "Kat Planı Şema.dxf"
    src.write_text("x", encoding="utf-8")
    p1 = unique_output_path(src, ".dwg")
    assert p1 == tmp_path / "Kat Planı Şema.dwg"
    p1.write_text("existing", encoding="utf-8")
    p2 = unique_output_path(src, ".dwg")
    assert p2 == tmp_path / "Kat Planı Şema_1.dwg"
    p2.write_text("existing2", encoding="utf-8")
    p3 = unique_output_path(src, ".dwg")
    assert p3 == tmp_path / "Kat Planı Şema_2.dwg"


def test_unique_output_dir_avoids_collision(tmp_path: Path):
    src = tmp_path / "Pafta 01.pdf"
    d1 = unique_output_dir(src)
    assert d1 == tmp_path / "Pafta 01_sayfalar"
    d1.mkdir()
    d2 = unique_output_dir(src)
    assert d2 == tmp_path / "Pafta 01_sayfalar_1"


def test_config_roundtrip_and_defaults(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg = load_config(cfg_path)
    assert isinstance(cfg, AppConfig)
    assert cfg.hotkey == "Alt+Q"
    assert cfg.dwg_version == "ACAD2018"
    assert cfg.auto_copy_clipboard is False
    for i in range(12):
        cfg.add_history(
            HistoryEntry(
                source=f"dosya_{i}.dxf",
                outputs=[f"dosya_{i}.dwg"],
                action="DWG",
                timestamp=f"2026-12-05T16:00:{i:02d}",
            )
        )
    assert len(cfg.recent_history) == 10
    assert cfg.recent_history[0].source == "dosya_11.dxf"
    save_config(cfg, cfg_path)
    reloaded = load_config(cfg_path)
    assert len(reloaded.recent_history) == 10
    assert reloaded.recent_history[0].action == "DWG"


def test_detect_external_tools_returns_all_keys(tmp_path: Path):
    fake_exe = tmp_path / "ODAFileConverter.exe"
    fake_exe.write_bytes(b"")
    status = detect_external_tools(overrides={"oda": str(fake_exe)})
    assert set(status.keys()) == {"ffmpeg", "oda", "autocad", "libreoffice", "word"}
    assert status["oda"].available is True
    assert status["oda"].path == str(fake_exe)
