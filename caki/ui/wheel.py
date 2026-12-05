"""Frameless translucent radial wheel menu supporting both click and hold-flick-release modes."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QWidget

from caki.converters.base import ConversionAction
from caki.converters.registry import WheelMenuPlan

from caki.ui.theme import INK, MINT

MORE_ACTION_ID = "__more__"


def action_icon(action):
    """Segoe MDL2 glyphs for the output family or operation."""
    if action.id == MORE_ACTION_ID:
        return chr(0xe712)
    if "compress" in action.id:
        return chr(0xe799)
    if action.multi_merge:
        return chr(0xe8c8)
    ext = (action.target_ext or "").strip(".").lower()
    for family, code in (
        ("jpg jpeg png gif bmp tif tiff webp ico svg avif psd heic", 0xeb9f),
        ("mp3 wav aac ogg flac m4a", 0xe8d6),
        ("mp4 mkv mov webm avi", 0xe714),
        ("stl obj glb gltf ply fbx dwg dxf", 0xe809),
        ("pdf", 0xea90),
    ):
        if ext in family.split():
            return chr(code)
    return chr(0xe8a5)


class RadialWheel(QWidget):
    """Dark glassmorphic radial wheel centered at the cursor."""

    action_selected = Signal(str)
    more_requested = Signal(list, QPointF)  # overflow actions, global pos
    cancelled = Signal()

    OUTER_RADIUS = 204.0
    INNER_RADIUS = 70.0
    WIDGET_SIZE = 440

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.Popup
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFixedSize(self.WIDGET_SIZE, self.WIDGET_SIZE)

        self.slices: list[ConversionAction] = []
        self._overflow: list[ConversionAction] = []
        self._summary: str = ""
        self._hovered_index: int = -1
        self._mode: str = "click"

    def open_for_plan(
        self,
        plan: WheelMenuPlan,
        center_global: QPointF | None = None,
        mode: str = "click",
    ) -> None:
        self._mode = mode
        self._overflow = list(plan.overflow)
        self._summary = plan.summary
        self.slices = list(plan.primary)
        if self._overflow:
            self.slices.append(
                ConversionAction(MORE_ACTION_ID, "Diğer...", "more", None)
            )
        self._hovered_index = -1

        pt = center_global if center_global is not None else QPointF(QCursor.pos())
        x = int(pt.x() - self.width() / 2)
        y = int(pt.y() - self.height() / 2)

        # Keep wheel inside current screen bounds
        screen = QApplication.screenAt(pt.toPoint()) or QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left() + 8, min(x, geo.right() - self.width() - 8))
            y = max(geo.top() + 8, min(y, geo.bottom() - self.height() - 8))

        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, mode == "hold")
        self.move(x, y)
        self.show()
        self.raise_()
        if mode != "hold":
            self.activateWindow()
        self.update()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        if mode == "click" and self.isVisible():
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            self.activateWindow()

    def slice_at_local_pos(self, pos: QPointF) -> ConversionAction | None:
        if not self.slices:
            return None
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        dx = pos.x() - cx
        dy = pos.y() - cy
        dist = math.hypot(dx, dy)
        if dist < self.INNER_RADIUS or dist > self.OUTER_RADIUS + 28.0:
            return None

        # Angle where 0° is straight up (12 o'clock), increasing clockwise
        angle = (math.degrees(math.atan2(dx, -dy)) + 360.0) % 360.0
        n = len(self.slices)
        step = 360.0 / n
        shifted = (angle + step / 2.0) % 360.0
        idx = int(shifted // step) % n
        return self.slices[idx]

    def complete_hold_selection(self) -> None:
        """Called when the user releases a held hotkey (hold-flick-release)."""
        if not self.isVisible():
            return
        local_pos = QPointF(self.mapFromGlobal(QCursor.pos()))
        hit = self.slice_at_local_pos(local_pos)
        self._commit_hit(hit)

    def _commit_hit(self, hit: ConversionAction | None) -> None:
        self.hide()
        if hit is None:
            self.cancelled.emit()
            return
        if hit.id == MORE_ACTION_ID:
            overflow = list(self._overflow)
            pos = QPointF(QCursor.pos())
            QTimer.singleShot(30, lambda ov=overflow, p=pos: self.more_requested.emit(ov, p))
            return
        self.action_selected.emit(hit.id)

    def mouseMoveEvent(self, event) -> None:
        hit = self.slice_at_local_pos(event.position())
        new_idx = self.slices.index(hit) if hit is not None else -1
        if new_idx != self._hovered_index:
            self._hovered_index = new_idx
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.cancelled.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self.slice_at_local_pos(event.position())
            self._commit_hit(hit)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        n = len(self.slices)

        # Outer subtle shadow ring
        shadow_rect = QRectF(
            cx - self.OUTER_RADIUS - 4,
            cy - self.OUTER_RADIUS - 4,
            (self.OUTER_RADIUS + 4) * 2,
            (self.OUTER_RADIUS + 4) * 2,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(INK))
        painter.drawEllipse(shadow_rect)

        if n > 0:
            step = 360.0 / n
            outer_rect = QRectF(
                cx - self.OUTER_RADIUS,
                cy - self.OUTER_RADIUS,
                self.OUTER_RADIUS * 2,
                self.OUTER_RADIUS * 2,
            )
            inner_rect = QRectF(
                cx - self.INNER_RADIUS,
                cy - self.INNER_RADIUS,
                self.INNER_RADIUS * 2,
                self.INNER_RADIUS * 2,
            )

            for i, act in enumerate(self.slices):
                # Qt angles: 0° is 3 o'clock, counter-clockwise positive
                center_cw = i * step  # clockwise from 12 o'clock
                start_cw = center_cw - step / 2.0
                qt_start = 90.0 - (start_cw + step)
                qt_span = step - 1.8  # clean thin gap between slices

                path = QPainterPath()
                path.arcMoveTo(outer_rect, qt_start + 0.9)
                path.arcTo(outer_rect, qt_start + 0.9, qt_span)
                path.arcTo(inner_rect, qt_start + 0.9 + qt_span, -qt_span)
                path.closeSubpath()

                is_hover = i == self._hovered_index
                fill = QColor(MINT if is_hover else "#203440")
                border = QColor(MINT if is_hover else "#38505e")

                painter.setBrush(fill)
                painter.setPen(QPen(border, 1.4))
                painter.drawPath(path)

                # Slice label
                rad = math.radians(center_cw)
                label_r = (self.INNER_RADIUS + self.OUTER_RADIUS) / 2.0
                lx = cx + label_r * math.sin(rad)
                ly = cy - label_r * math.cos(rad)

                icon = QFont("Segoe MDL2 Assets")
                icon.setPixelSize(21)
                painter.setFont(icon)
                painter.setPen(QColor(INK if is_hover else MINT))
                painter.drawText(QRectF(lx-16, ly-28, 32, 25),
                                 Qt.AlignmentFlag.AlignCenter, action_icon(act))

                font = QFont("Segoe UI Semibold")
                font.setPixelSize(14)
                painter.setFont(font)
                painter.setPen(QColor(INK if is_hover else "#edf6fa"))
                painter.drawText(QRectF(lx-46, ly+2, 92, 42),
                                 Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap,
                                 act.label)

        # Center hub (summary + cancel zone)
        hub_rect = QRectF(
            cx - self.INNER_RADIUS + 3,
            cy - self.INNER_RADIUS + 3,
            (self.INNER_RADIUS - 3) * 2,
            (self.INNER_RADIUS - 3) * 2,
        )
        painter.setBrush(QColor(INK))
        painter.setPen(QPen(QColor("#415866"), 1))
        painter.drawEllipse(hub_rect)

        for value, offset, size, color in (
            ("Çakı", -26, 23, MINT),
            (self._summary, 1, 14, "#edf6fa"),
            ("Esc  ·  İptal", 28, 12, "#adc3cf"),
        ):
            font = QFont("Segoe UI Semibold")
            font.setPixelSize(size)
            painter.setFont(font)
            painter.setPen(QColor(color))
            label = painter.fontMetrics().elidedText(value, Qt.TextElideMode.ElideMiddle, 118)
            painter.drawText(QRectF(cx-60, cy+offset-18, 120, 36),
                             Qt.AlignmentFlag.AlignCenter, label)
