from caki.platform.hotkey import HOLD_THRESHOLD_MS, classify_press_mode, parse_hotkey
from caki.platform.windows import (
    CONTEXT_MENU_KEY,
    is_explorer_class_name,
    format_context_menu_command,
)


def test_foreground_guard_allows_only_explorer_and_desktop():
    assert is_explorer_class_name("CabinetWClass") is True
    assert is_explorer_class_name("ExploreWClass") is True
    assert is_explorer_class_name("Progman") is True
    assert is_explorer_class_name("WorkerW") is True
    assert is_explorer_class_name("3DSMAX") is False
    assert is_explorer_class_name("AfxMDIFrame140u") is False
    assert is_explorer_class_name("Photoshop") is False
    assert is_explorer_class_name("Chrome_WidgetWin_1") is False


def test_hotkey_parser_and_hold_threshold():
    parsed = parse_hotkey("Alt+Q")
    assert parsed.alt is True
    assert parsed.ctrl is False
    assert parsed.shift is False
    assert parsed.vk == ord("Q")

    parsed2 = parse_hotkey("Ctrl+Shift+Space")
    assert parsed2.ctrl is True
    assert parsed2.shift is True
    assert parsed2.vk == 0x20

    assert classify_press_mode(HOLD_THRESHOLD_MS - 1) == "click"
    assert classify_press_mode(HOLD_THRESHOLD_MS) == "hold"
    assert classify_press_mode(450) == "hold"


def test_context_menu_command_format():
    assert CONTEXT_MENU_KEY == r"Software\Classes\*\shell\CakiConvert"
    cmd = format_context_menu_command(r"C:\caki\pythonw.exe", ["-m", "caki"])
    assert '"%1"' in cmd
    assert "pythonw.exe" in cmd
