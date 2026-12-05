"""Frameless translucent radial wheel menu supporting both click and hold-flick-release modes."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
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

MORE_ACTION_ID = "__more__"


class RadialWheel(QWidget):
    """Dark glassmorphic radial wheel centered at the cursor."""

    action_selected = Signal(str)
    more_requested = Signal(list, QPointF)  # overflow actions, global pos
    cancelled = Signal()

    OUTER_RADIUS = 152.0
    INNER_RADIUS = 56.0
    WIDGET_SIZE = 340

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
            self.more_requested.emit(list(self._overflow), QPointF(QCursor.pos()))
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
        painter.setBrush(QColor(10, 12, 18, 120))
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
                if is_hover:
                    fill = QColor(45, 136, 255, 240)
                    border = QColor(145, 200, 255, 255)
                elif act.id == MORE_ACTION_ID:
                    fill = QColor(42, 46, 58, 232)
                    border = QColor(95, 105, 125, 180)
                else:
                    fill = QColor(24, 28, 38, 235)
                    border = QColor(72, 82, 102, 175)

                painter.setBrush(fill)
                painter.setPen(QPen(border, 1.4))
                painter.drawPath(path)

                # Slice label
                rad = math.radians(center_cw)
                label_r = (self.INNER_RADIUS + self.OUTER_RADIUS) / 2.0
                lx = cx + label_r * math.sin(rad)
                ly = cy - label_r * math.cos(rad)

                font = QFont("Segoe UI", 9, QFont.Weight.DemiBold if is_hover else QFont.Weight.Medium)
                painter.setFont(font)
                painter.setPen(QColor(255, 255, 255) if is_hover else QColor(232, 236, 245))
                text_rect = QRectF(lx - 44, ly - 16, 88, 32)
                painter.drawText(
                    text_rect,
                    Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                    act.label,
                )

        # Center hub (summary + cancel zone)
        hub_rect = QRectF(
            cx - self.INNER_RADIUS + 3,
            cy - self.INNER_RADIUS + 3,
            (self.INNER_RADIUS - 3) * 2,
            (self.INNER_RADIUS - 3) * 2,
        )
        painter.setBrush(QColor(17, 20, 28, 245))
        painter.setPen(QPen(QColor(90, 102, 126, 200), 1.5))
        painter.drawEllipse(hub_rect)

        painter.setPen(QColor(140, 195, 255))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.drawText(
            QRectF(cx - 46, cy - 26, 92, 20),
            Qt.AlignmentFlag.AlignCenter,
            "ÇAKI",
        )

        painter.setPen(QColor(215, 222, 235))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(
            QRectF(cx - 46, cy - 4, 92, 24),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            self._summary or "İptal",
        )
