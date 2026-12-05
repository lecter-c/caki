import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import patch

from caki.updater import (
    UpdateInfo,
    build_apply_script,
    check_for_update,
    is_newer_version,
    parse_version,
)


def test_parse_version_and_comparison():
    assert parse_version("v0.2.0") == (0, 2, 0)
    assert parse_version("0.10.1") == (0, 10, 1)
    assert is_newer_version("v0.2.0", "0.1.0") is True
    assert is_newer_version("v0.10.0", "0.2.0") is True
    assert is_newer_version("v0.2.0", "0.2.0") is False
    assert is_newer_version("v0.1.9", "0.2.0") is False


def test_check_for_update_detects_newer_release():
    payload = {
        "tag_name": "v0.3.0",
        "html_url": "https://github.com/lecter-c/caki/releases/tag/v0.3.0",
        "body": "Yeni özellikler",
        "assets": [
            {
                "name": "Caki-v0.3.0-Windows.zip",
                "browser_download_url": "https://example.com/Caki-v0.3.0-Windows.zip",
            }
        ],
    }

    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    raw = json.dumps(payload).encode("utf-8")
    with patch("caki.updater.urllib.request.urlopen", return_value=FakeResp(raw)):
        info = check_for_update(current_version="0.2.0")
        assert isinstance(info, UpdateInfo)
        assert info.version == "0.3.0"
        assert info.download_url == "https://example.com/Caki-v0.3.0-Windows.zip"


def test_check_for_update_returns_none_when_offline():
    with patch(
        "caki.updater.urllib.request.urlopen",
        side_effect=urllib.error.URLError("offline"),
    ):
        assert check_for_update(current_version="0.2.0") is None


def test_build_apply_script_contains_robocopy_and_relaunch(tmp_path: Path):
    src = tmp_path / "new_caki"
    dst = tmp_path / "installed_caki"
    script = build_apply_script(src, dst, current_pid=12345)
    assert "12345" in script
    assert "robocopy" in script
    assert "Caki.exe" in script
