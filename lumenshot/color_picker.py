"""Lazy-loaded standalone on-screen Color Picker with HEX / RGB / HSL and 12-color history."""

from __future__ import annotations

import colorsys
from typing import List

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from . import APP_NAME
from .config import AppConfig
from .icons import create_app_icon
from .theme import build_dialog_qss


def format_color_values(c: QColor) -> tuple[str, str, str]:
    hex_s = c.name().upper()
    rgb_s = f"rgb({c.red()}, {c.green()}, {c.blue()})"
    h, l, s = colorsys.rgb_to_hls(c.red() / 255.0, c.green() / 255.0, c.blue() / 255.0)
    hsl_s = f"hsl({int(round(h * 360))}, {int(round(s * 100))}%, {int(round(l * 100))}%)"
    return hex_s, rgb_s, hsl_s


class ColorPickerDialog(QDialog):
    """Interactive screen eyedropper with HEX / RGB / HSL copy buttons & recent 12-color palette."""

    color_copied = Signal(str)
    closed = Signal(object)

    def __init__(self, config: AppConfig) -> None:
        super().__init__(None)
        self._config = config
        self._picking = True
        self._current = QColor(config.recent_colors[0]) if config.recent_colors else QColor(config.accent_color)

        tokens = config.theme()
        self.setWindowTitle(f"Пипетка — {APP_NAME}")
        self.setWindowIcon(create_app_icon())
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setFixedSize(360, 320)
        self.setStyleSheet(build_dialog_qss(tokens))
        self.setWindowOpacity(max(0.45, tokens.tool_opacity / 100.0))

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Header + swatch
        top = QHBoxLayout()
        top.setSpacing(12)
        self._swatch = QFrame(self)
        self._swatch.setFixedSize(54, 54)
        top.addWidget(self._swatch)

        col = QVBoxLayout()
        col.setSpacing(2)
        title = QLabel("Экранная пипетка", self)
        title.setObjectName("Title")
        self._status = QLabel("Наведите курсор и нажмите Space / Клик для фиксации", self)
        self._status.setObjectName("Muted")
        self._status.setWordWrap(True)
        col.addWidget(title)
        col.addWidget(self._status)
        top.addLayout(col, 1)
        root.addLayout(top)

        # Value copy rows (HEX, RGB, HSL)
        self._hex_btn = self._make_copy_row(root, "HEX")
        self._rgb_btn = self._make_copy_row(root, "RGB")
        self._hsl_btn = self._make_copy_row(root, "HSL")

        # Toggle pick button
        self._pick_btn = QPushButton("Пауза / Зафиксировать цвет (Space)", self)
        self._pick_btn.setObjectName("Primary")
        self._pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pick_btn.clicked.connect(self._toggle_pick)
        root.addWidget(self._pick_btn)

        # Recent 12 colors grid
        pal_lbl = QLabel("Последние 12 цветов:", self)
        pal_lbl.setObjectName("Muted")
        root.addWidget(pal_lbl)

        self._pal_grid = QGridLayout()
        self._pal_grid.setSpacing(6)
        root.addLayout(self._pal_grid)

        self._refresh_palette()
        self._update_color_ui(self._current)

        # Lightweight sampling timer — runs ONLY while picking is active!
        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._sample_cursor_pixel)
        self._timer.start()

    def _make_copy_row(self, parent_lay: QVBoxLayout, label: str) -> QPushButton:
        row = QHBoxLayout()
        lbl = QLabel(label, self)
        lbl.setFixedWidth(36)
        lbl.setObjectName("Muted")
        btn = QPushButton("", self)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda checked=False, b=btn: self._copy_text(b.text()))
        row.addWidget(lbl)
        row.addWidget(btn, 1)
        parent_lay.addLayout(row)
        return btn

    def _copy_text(self, text: str) -> None:
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._status.setText(f"Скопировано: {text}")
        self.color_copied.emit(text)

    def _sample_cursor_pixel(self) -> None:
        if not self._picking:
            return
        pos = QCursor.pos()
        if self.geometry().contains(pos):
            return
        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        sg = screen.geometry()
        pm = screen.grabWindow(0, pos.x() - sg.x(), pos.y() - sg.y(), 1, 1)
        if not pm.isNull():
            c = QColor(pm.toImage().pixel(0, 0))
            self._current = c
            self._update_color_ui(c)

    def _toggle_pick(self) -> None:
        self._picking = not self._picking
        if not self._picking:
            self._timer.stop()
            hx = self._current.name().upper()
            self._record_color(hx)
            self._copy_text(hx)
            self._pick_btn.setText("Продолжить захват цвета (Space)")
        else:
            self._status.setText("Наведите курсор и нажмите Space для фиксации")
            self._pick_btn.setText("Зафиксировать цвет (Space)")
            self._timer.start()

    def _record_color(self, hex_str: str) -> None:
        colors: List[str] = [c for c in self._config.recent_colors if c.upper() != hex_str.upper()]
        colors.insert(0, hex_str)
        self._config.recent_colors = colors[:12]
        self._config.save()
        self._refresh_palette()

    def _refresh_palette(self) -> None:
        while self._pal_grid.count():
            w = self._pal_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        colors = self._config.recent_colors[:12]
        for idx, hx in enumerate(colors):
            btn = QPushButton(self)
            btn.setFixedSize(22, 22)
            btn.setToolTip(hx)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border-radius: 6px; "
                f"border: 1.5px solid rgba(255,255,255,0.3); padding: 0; }}"
                f"QPushButton:hover {{ border: 2px solid #FFFFFF; }}"
            )
            btn.clicked.connect(lambda checked=False, h=hx: self._select_saved_color(h))
            self._pal_grid.addWidget(btn, idx // 12, idx % 12)

    def _select_saved_color(self, hx: str) -> None:
        self._picking = False
        self._timer.stop()
        self._current = QColor(hx)
        self._update_color_ui(self._current)
        self._copy_text(hx)
        self._pick_btn.setText("Продолжить захват цвета (Space)")

    def _update_color_ui(self, c: QColor) -> None:
        hx, rgb, hsl = format_color_values(c)
        self._swatch.setStyleSheet(
            f"background-color: {hx}; border-radius: 10px; border: 2px solid rgba(255,255,255,0.35);"
        )
        self._hex_btn.setText(hx)
        self._rgb_btn.setText(rgb)
        self._hsl_btn.setText(hsl)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._toggle_pick()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        self._timer.stop()
        self.closed.emit(self)
        super().closeEvent(event)
