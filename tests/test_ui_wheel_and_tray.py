from pathlib import Path

from PySide6.QtCore import QPointF, Qt

from caki.app import build_default_registry
from caki.converters.base import ConversionAction
from caki.converters.registry import WheelMenuPlan
from caki.ui.quick_picker import QuickPicker
from caki.ui.wheel import MORE_ACTION_ID, RadialWheel


def test_radial_wheel_slice_geometry_and_center_cancel(qtbot):
    actions = [
        ConversionAction(f"act_{i}", f"FMT{i}", "image", f".f{i}")
        for i in range(6)
    ]
    overflow = [ConversionAction("act_extra", "ICO", "image", ".ico")]
    plan = WheelMenuPlan(primary=actions, overflow=overflow, summary="render.png")

    wheel = RadialWheel()
    qtbot.addWidget(wheel)
    wheel.open_for_plan(plan, center_global=QPointF(400, 400), mode="click")

    assert len(wheel.slices) == 7  # 6 primary + "Diğer..."
    assert wheel.slices[-1].id == MORE_ACTION_ID

    center = QPointF(wheel.width() / 2, wheel.height() / 2)
    assert wheel.slice_at_local_pos(center) is None

    # Moving straight up from center hits slice 0
    top_pos = QPointF(center.x(), center.y() - 100)
    hit = wheel.slice_at_local_pos(top_pos)
    assert hit is not None
    assert hit.id == "act_0"

    selected: list[str] = []
    wheel.action_selected.connect(lambda aid: selected.append(aid))
    qtbot.keyPress(wheel, Qt.Key.Key_Escape)
    assert selected == []
    assert not wheel.isVisible()


def test_quick_picker_filters_turkish_and_format_names(qtbot):
    overflow = [
        ConversionAction("to_wav", "WAV (Ses)", "media", ".wav"),
        ConversionAction("to_avi", "AVI", "media", ".avi"),
        ConversionAction("to_flac", "FLAC", "media", ".flac"),
    ]
    picker = QuickPicker()
    qtbot.addWidget(picker)
    picker.open_for_actions(overflow, pos_global=QPointF(300, 300))

    picked: list[str] = []
    picker.action_selected.connect(lambda aid: picked.append(aid))

    qtbot.keyClicks(picker.search_input, "wav")
    assert picker.list_widget.count() == 1
    qtbot.keyPress(picker.search_input, Qt.Key.Key_Return)
    assert picked == ["to_wav"]


def test_clicking_more_slice_opens_visible_quick_picker_and_selects_action(qtbot):
    actions = [
        ConversionAction(f"act_{i}", f"FMT{i}", "image", f".f{i}")
        for i in range(7)
    ]
    overflow = [
        ConversionAction("to_tiff", "TIFF", "image", ".tiff"),
        ConversionAction("to_ico", "ICO", "image", ".ico"),
    ]
    plan = WheelMenuPlan(primary=actions, overflow=overflow, summary="render.png")

    wheel = RadialWheel()
    picker = QuickPicker()
    qtbot.addWidget(wheel)
    qtbot.addWidget(picker)
    wheel.more_requested.connect(lambda ov, pos: picker.open_for_actions(ov, pos))

    wheel.open_for_plan(plan, center_global=QPointF(500, 500), mode="click")
    more_slice = wheel.slices[-1]
    assert more_slice.id == MORE_ACTION_ID

    # Commit the "Diğer..." slice and verify QuickPicker stays open & receives keyboard input
    wheel._commit_hit(more_slice)
    qtbot.waitUntil(lambda: picker.isVisible(), timeout=1500)
    qtbot.wait(80)
    assert picker.isVisible() is True

    # Down arrow from search box should move list selection from row 0 (TIFF) to row 1 (ICO)
    assert picker.list_widget.currentRow() == 0
    qtbot.keyPress(picker.search_input, Qt.Key.Key_Down)
    assert picker.list_widget.currentRow() == 1

    picked: list[str] = []
    picker.action_selected.connect(lambda aid: picked.append(aid))
    qtbot.keyPress(picker.search_input, Qt.Key.Key_Return)
    assert picked == ["to_ico"]


def test_app_registry_registers_all_5_converter_categories():
    reg = build_default_registry()
    assert len(reg.converters) == 5
    for sample in [
        "plan.dxf",
        "plan.dwg",
        "render.jpg",
        "katman.psd",
        "pafta.pdf",
        "video.mp4",
        "ses.mp3",
        "masa.obj",
        "maket.stl",
        "model.glb",
    ]:
        plan = reg.plan_wheel([Path(sample)])
        assert len(plan.primary) >= 1, f"No actions for {sample}"
