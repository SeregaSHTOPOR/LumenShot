"""Floating popovers for CaptureOverlay: Inline HSV Color Picker, 20-Shape Picker, and 280+ Sticker Picker.

All popovers live as child widgets of CaptureOverlay so they ALWAYS stay above the fullscreen
WindowStaysOnTopHint overlay (fixing Win32 QColorDialog opening invisibly behind the overlay).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QImage,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .annotations import SHAPE_CATALOG, STROKE_ONLY_SHAPES, build_shape_path
from .theme import ThemeTokens, build_toolbar_qss

PALETTE_COLORS = [
    "#FF3B5C",  # Vibrant Crimson
    "#FF7A1A",  # Modern Orange
    "#FACC15",  # Sun Yellow
    "#22C55E",  # Emerald
    "#06B6D4",  # Cyan
    "#6366F1",  # Indigo
    "#A855F7",  # Purple
    "#EC4899",  # Pink
    "#FFFFFF",  # White
    "#0F172A",  # Slate Dark
]


def _add_popover_shadow(widget: QWidget) -> None:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(24)
    shadow.setOffset(0, 6)
    shadow.setColor(QColor(0, 0, 0, 155))
    widget.setGraphicsEffect(shadow)


class _HsvSquare(QWidget):
    """Interactive 2D Saturation x Value spectrum widget."""

    sv_changed = Signal(float, float)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(228, 128)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._h: float = 0.0
        self._s: float = 1.0
        self._v: float = 1.0
        self._dragging = False
        self._cache_hue: float = -1.0
        self._cache_img: Optional[QImage] = None

    def set_hsv(self, h: float, s: float, v: float) -> None:
        self._h = max(0.0, min(359.0, h))
        self._s = max(0.0, min(1.0, s))
        self._v = max(0.0, min(1.0, v))
        self.update()

    def _rebuild_cache(self) -> None:
        w, h = self.width(), self.height()
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(img)
        base = QColor.fromHsv(int(round(self._h)) % 360, 255, 255)
        g_sat = QLinearGradient(0, 0, w, 0)
        g_sat.setColorAt(0.0, QColor("#FFFFFF"))
        g_sat.setColorAt(1.0, base)
        p.fillRect(0, 0, w, h, g_sat)

        g_val = QLinearGradient(0, 0, 0, h)
        g_val.setColorAt(0.0, QColor(0, 0, 0, 0))
        g_val.setColorAt(1.0, QColor(0, 0, 0, 255))
        p.fillRect(0, 0, w, h, g_val)
        p.end()
        self._cache_img = img
        self._cache_hue = self._h

    def paintEvent(self, event) -> None:
        if self._cache_img is None or abs(self._cache_hue - self._h) > 0.5:
            self._rebuild_cache()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._cache_img is not None:
            p.drawImage(0, 0, self._cache_img)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(0, 0, self.width() - 1, self.height() - 1)

        cx = self._s * (self.width() - 1)
        cy = (1.0 - self._v) * (self.height() - 1)
        p.setPen(QPen(QColor(0, 0, 0, 180), 3.0))
        p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        p.setPen(QPen(QColor("#FFFFFF"), 1.8))
        p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
        p.end()

    def _update_from_pos(self, pos: QPointF) -> None:
        self._s = max(0.0, min(1.0, pos.x() / max(1, self.width() - 1)))
        self._v = max(0.0, min(1.0, 1.0 - pos.y() / max(1, self.height() - 1)))
        self.update()
        self.sv_changed.emit(self._s, self._v)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._update_from_pos(event.position())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._update_from_pos(event.position())
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._dragging = False
        event.accept()


class _HueBar(QWidget):
    """Interactive horizontal 0..360 rainbow Hue selector bar."""

    hue_changed = Signal(float)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(228, 18)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._h: float = 0.0
        self._dragging = False

    def set_hue(self, h: float) -> None:
        self._h = max(0.0, min(359.0, h))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bar = QRectF(1, 3, self.width() - 2, self.height() - 6)
        grad = QLinearGradient(bar.left(), 0, bar.right(), 0)
        for i, hx in enumerate(("#FF0000", "#FFFF00", "#00FF00", "#00FFFF", "#0000FF", "#FF00FF", "#FF0000")):
            grad.setColorAt(i / 6.0, QColor(hx))
        p.setPen(QPen(QColor(255, 255, 255, 65), 1.0))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(bar, 6.0, 6.0)

        x = bar.left() + (self._h / 359.0) * bar.width()
        p.setPen(QPen(QColor("#0F172A"), 2.0))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(x, self.height() / 2.0), 7.0, 7.0)
        p.end()

    def _update_from_pos(self, pos: QPointF) -> None:
        frac = max(0.0, min(1.0, (pos.x() - 1.0) / max(1.0, self.width() - 2.0)))
        self._h = frac * 359.0
        self.update()
        self.hue_changed.emit(self._h)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._update_from_pos(event.position())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self._update_from_pos(event.position())
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._dragging = False
        event.accept()


class InlineColorPopover(QFrame):
    """Preset swatch palette + expandable inline HSV spectrum picker (always stays above overlay!)."""

    color_selected = Signal(QColor)
    size_changed = Signal()

    def __init__(self, initial_color: QColor, recent_colors: List[str], tokens: ThemeTokens, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("FloatingBar")
        self.setStyleSheet(build_toolbar_qss(tokens))
        _add_popover_shadow(self)

        self._h = max(0.0, float(initial_color.hsvHueF() * 360.0)) if initial_color.hsvHueF() >= 0 else 0.0
        self._s = initial_color.hsvSaturationF()
        self._v = initial_color.valueF()
        self._exact_color: Optional[QColor] = QColor(initial_color)
        self._recent_colors = list(recent_colors)

        root = QVBoxLayout(self)
        root.setContentsMargins(9, 9, 9, 9)
        root.setSpacing(8)

        # Row 1: Preset colors + '+' toggle for inline custom HSV spectrum
        row = QHBoxLayout()
        row.setSpacing(5)
        for hex_col in PALETTE_COLORS:
            btn = self._make_swatch(hex_col)
            row.addWidget(btn)

        self._custom_btn = QPushButton("+", self)
        self._custom_btn.setFixedSize(22, 22)
        self._custom_btn.setCheckable(True)
        self._custom_btn.setToolTip("Выбрать свой цвет (палитра HSV / HEX)")
        self._custom_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._custom_btn.setStyleSheet(
            "QPushButton { background-color: rgba(255,255,255,0.14); color: #FFFFFF; "
            "border-radius: 11px; font-weight: bold; font-size: 13px; border: 1px solid rgba(255,255,255,0.32); }"
            "QPushButton:hover { background-color: rgba(255,255,255,0.26); }"
            "QPushButton:checked { background-color: #6366F1; border: 1px solid #FFFFFF; }"
        )
        self._custom_btn.clicked.connect(self._toggle_custom_panel)
        row.addWidget(self._custom_btn)
        root.addLayout(row)

        # Optional Row 1b: Recent custom colors
        self._recent_row_widget = QWidget(self)
        self._recent_row_widget.setStyleSheet("background: transparent;")
        self._recent_lay = QHBoxLayout(self._recent_row_widget)
        self._recent_lay.setContentsMargins(0, 0, 0, 0)
        self._recent_lay.setSpacing(5)
        root.addWidget(self._recent_row_widget)
        self._rebuild_recent_row()

        # Expandable inline HSV Spectrum panel
        self._custom_panel = QWidget(self)
        self._custom_panel.setStyleSheet("background: transparent;")
        cp = QVBoxLayout(self._custom_panel)
        cp.setContentsMargins(0, 4, 0, 0)
        cp.setSpacing(7)

        self._hsv_sq = _HsvSquare(self._custom_panel)
        self._hsv_sq.set_hsv(self._h, self._s, self._v)
        self._hsv_sq.sv_changed.connect(self._on_sv_changed)
        cp.addWidget(self._hsv_sq, 0, Qt.AlignmentFlag.AlignCenter)

        self._hue_bar = _HueBar(self._custom_panel)
        self._hue_bar.set_hue(self._h)
        self._hue_bar.hue_changed.connect(self._on_hue_changed)
        cp.addWidget(self._hue_bar, 0, Qt.AlignmentFlag.AlignCenter)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        self._preview_lbl = QLabel(self._custom_panel)
        self._preview_lbl.setFixedSize(26, 26)
        bottom.addWidget(self._preview_lbl)

        self._hex_edit = QLineEdit(initial_color.name().upper(), self._custom_panel)
        self._hex_edit.setFixedHeight(26)
        self._hex_edit.setMaxLength(7)
        self._hex_edit.setStyleSheet(
            "QLineEdit { background: rgba(15, 23, 42, 210); color: #F8FAFC; "
            "border: 1px solid rgba(255,255,255,0.22); border-radius: 6px; "
            "padding: 0 7px; font-family: Consolas; font-size: 12px; font-weight: 700; }"
        )
        self._hex_edit.textEdited.connect(self._on_hex_typed)
        self._hex_edit.returnPressed.connect(self._apply_custom_color)
        bottom.addWidget(self._hex_edit, 1)

        ok_btn = QPushButton("ОК", self._custom_panel)
        ok_btn.setObjectName("PrimaryAction")
        ok_btn.setFixedHeight(26)
        ok_btn.setFixedWidth(48)
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self._apply_custom_color)
        bottom.addWidget(ok_btn)
        cp.addLayout(bottom)

        self._custom_panel.hide()
        root.addWidget(self._custom_panel)

        self._sync_preview()
        self.adjustSize()
        self.hide()

    def _make_swatch(self, hex_col: str) -> QPushButton:
        btn = QPushButton(self)
        btn.setFixedSize(22, 22)
        btn.setToolTip(hex_col.upper())
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {hex_col}; border-radius: 11px; "
            f"border: 2px solid rgba(255,255,255,0.28); }}"
            f"QPushButton:hover {{ border: 2px solid #FFFFFF; }}"
        )
        btn.clicked.connect(lambda checked=False, c=hex_col: self._pick(QColor(c)))
        return btn

    def _rebuild_recent_row(self) -> None:
        while self._recent_lay.count():
            item = self._recent_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        valid = [c for c in self._recent_colors if QColor(c).isValid()][:8]
        if not valid:
            self._recent_row_widget.hide()
            return
        lbl = QLabel("Недавние:", self._recent_row_widget)
        lbl.setStyleSheet("color: rgba(226, 232, 240, 0.72); font-size: 10px; font-weight: 600;")
        self._recent_lay.addWidget(lbl)
        for hx in valid:
            self._recent_lay.addWidget(self._make_swatch(hx))
        self._recent_lay.addStretch()
        self._recent_row_widget.show()

    def set_current_color(self, color: QColor) -> None:
        if not color.isValid():
            return
        hf = color.hsvHueF()
        if hf >= 0:
            self._h = float(hf * 360.0)
        self._s = color.hsvSaturationF()
        self._v = color.valueF()
        self._exact_color = QColor(color)
        self._hsv_sq.set_hsv(self._h, self._s, self._v)
        self._hue_bar.set_hue(self._h)
        self._sync_preview()

    def _current_color(self) -> QColor:
        if self._exact_color is not None and self._exact_color.isValid():
            return QColor(self._exact_color)
        return QColor.fromHsvF(
            max(0.0, min(0.9999, self._h / 360.0)),
            max(0.0, min(1.0, self._s)),
            max(0.0, min(1.0, self._v)),
        )

    def _sync_preview(self, update_hex: bool = True) -> None:
        col = self._current_color()
        hx = col.name().upper()
        self._preview_lbl.setStyleSheet(
            f"background-color: {hx}; border-radius: 6px; border: 1.5px solid rgba(255,255,255,0.65);"
        )
        if update_hex:
            self._hex_edit.blockSignals(True)
            self._hex_edit.setText(hx)
            self._hex_edit.blockSignals(False)

    def _on_sv_changed(self, s: float, v: float) -> None:
        self._exact_color = None
        self._s = s
        self._v = v
        self._sync_preview()

    def _on_hue_changed(self, h: float) -> None:
        self._exact_color = None
        self._h = h
        self._hsv_sq.set_hsv(self._h, self._s, self._v)
        self._sync_preview()

    def _on_hex_typed(self, text: str) -> None:
        t = text.strip()
        if not t.startswith("#"):
            t = "#" + t
        if len(t) == 7:
            c = QColor(t)
            if c.isValid():
                hf = c.hsvHueF()
                if hf >= 0:
                    self._h = float(hf * 360.0)
                self._s = c.hsvSaturationF()
                self._v = c.valueF()
                self._exact_color = QColor(c)
                self._hsv_sq.set_hsv(self._h, self._s, self._v)
                self._hue_bar.set_hue(self._h)
                self._sync_preview(update_hex=False)

    def _toggle_custom_panel(self) -> None:
        show = not self._custom_panel.isVisible()
        self._custom_panel.setVisible(show)
        self._custom_btn.setChecked(show)
        self.adjustSize()
        self.size_changed.emit()

    def _apply_custom_color(self) -> None:
        col = self._current_color()
        hx = col.name().upper()
        if hx not in PALETTE_COLORS:
            self._recent_colors = [hx] + [c for c in self._recent_colors if c.upper() != hx]
            self._recent_colors = self._recent_colors[:8]
            self._rebuild_recent_row()
        self._custom_panel.hide()
        self._custom_btn.setChecked(False)
        self.adjustSize()
        self.hide()
        self.color_selected.emit(col)

    def _pick(self, color: QColor) -> None:
        self.set_current_color(color)
        self._custom_panel.hide()
        self._custom_btn.setChecked(False)
        self.adjustSize()
        self.hide()
        self.color_selected.emit(color)

    def recent_colors(self) -> List[str]:
        return list(self._recent_colors)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        event.accept()


def make_shape_preview_icon(shape_kind: str, color: str = "#E2E8F0", size: int = 20, filled: bool = False) -> QIcon:
    """Render a crisp HiDPI preview icon for any of the 20 shapes."""
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(2.8, 2.8, size - 5.6, size - 5.6)
    path = build_shape_path(shape_kind, rect)
    c = QColor(color)
    if filled and shape_kind not in STROKE_ONLY_SHAPES:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
    else:
        p.setPen(QPen(c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.end()
    return QIcon(pm)


class ShapePickerPopover(QFrame):
    """Compact 5x4 floating grid of 20 geometric vector shapes."""

    shape_selected = Signal(str, str)  # (shape_kind, title)

    def __init__(self, current_shape: str, tokens: ThemeTokens, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("FloatingBar")
        self.setStyleSheet(build_toolbar_qss(tokens))
        _add_popover_shadow(self)

        self._tokens = tokens
        self._buttons: Dict[str, QPushButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSpacing(6)

        hdr = QLabel("Фигуры (Shift — ровно • F — заливка)", self)
        hdr.setStyleSheet(f"color: {tokens.muted}; font-size: 11px; font-weight: 600;")
        root.addWidget(hdr)

        grid = QGridLayout()
        grid.setSpacing(4)
        glyph_col = "#00F0FF" if tokens.style == "cyberpunk" else ("#FCE3A6" if tokens.style == "steampunk" else "#E2E8F0")

        for idx, (kind, title) in enumerate(SHAPE_CATALOG):
            btn = QPushButton(self)
            btn.setFixedSize(36, 36)
            btn.setCheckable(True)
            btn.setChecked(kind == current_shape)
            btn.setToolTip(title)
            btn.setIcon(make_shape_preview_icon(kind, glyph_col, 20))
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=kind, t=title: self._pick(k, t))
            grid.addWidget(btn, idx // 5, idx % 5)
            self._buttons[kind] = btn

        root.addLayout(grid)
        self.adjustSize()
        self.hide()

    def set_selected_shape(self, shape_kind: str) -> None:
        for k, btn in self._buttons.items():
            btn.setChecked(k == shape_kind)

    def _pick(self, kind: str, title: str) -> None:
        self.set_selected_shape(kind)
        self.hide()
        self.shape_selected.emit(kind, title)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        event.accept()


class StickerPickerPopover(QFrame):
    """Lazy-built scrollable 280+ Sticker Picker with 9 category tabs & live search."""

    sticker_selected = Signal(str, str)  # (sticker_id, title)

    def __init__(self, tokens: ThemeTokens, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("FloatingBar")
        self.setStyleSheet(build_toolbar_qss(tokens))
        _add_popover_shadow(self)

        from .stickers import STICKER_CATEGORIES

        self._tokens = tokens
        self._active_cat = STICKER_CATEGORIES[0][0]
        self._cat_buttons: Dict[str, QPushButton] = {}

        self.setFixedSize(346, 378)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 9, 10, 9)
        root.setSpacing(7)

        # Search bar
        self._search = QLineEdit(self)
        self._search.setPlaceholderText("🔍 Поиск стикеров (огонь, bug, кот, ok...)")
        self._search.setFixedHeight(28)
        self._search.setStyleSheet(
            "QLineEdit { background: rgba(15, 23, 42, 200); color: #F8FAFC; "
            "border: 1px solid rgba(255,255,255,0.18); border-radius: 7px; "
            "padding: 0 9px; font-size: 12px; }"
        )
        self._search.textChanged.connect(self._populate_grid)
        root.addWidget(self._search)

        # 9 Category Icon Tabs
        cat_row = QHBoxLayout()
        cat_row.setSpacing(3)
        for cat_key, icon_char, cat_name in STICKER_CATEGORIES:
            cb = QPushButton(icon_char, self)
            cb.setFixedSize(33, 30)
            cb.setCheckable(True)
            cb.setChecked(cat_key == self._active_cat)
            cb.setToolTip(cat_name)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setStyleSheet(
                "QPushButton { font-family: 'Segoe UI Emoji'; font-size: 15px; border-radius: 7px; }"
                "QPushButton:checked { background-color: rgba(99, 102, 241, 0.42); border: 1px solid rgba(165, 180, 252, 0.85); }"
            )
            cb.clicked.connect(lambda checked=False, k=cat_key: self._select_category(k))
            cat_row.addWidget(cb)
            self._cat_buttons[cat_key] = cb
        root.addLayout(cat_row)

        # Scrollable sticker grid
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 7px; background: transparent; }"
            "QScrollBar::handle:vertical { background: rgba(255,255,255,0.22); border-radius: 3px; min-height: 24px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
        )
        self._grid_host = QWidget(self._scroll)
        self._grid_host.setStyleSheet("background: transparent;")
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(2, 2, 4, 2)
        self._grid.setSpacing(4)
        self._scroll.setWidget(self._grid_host)
        root.addWidget(self._scroll, 1)

        # Bottom tip
        tip = QLabel("Клик — поставить • Потянуть — размер • Колёсико — масштаб", self)
        tip.setStyleSheet(f"color: {tokens.muted}; font-size: 10px;")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(tip)

        self._populate_grid()
        self.hide()

    def _select_category(self, cat_key: str) -> None:
        self._active_cat = cat_key
        for k, btn in self._cat_buttons.items():
            btn.setChecked(k == cat_key)
        if self._search.text():
            self._search.blockSignals(True)
            self._search.clear()
            self._search.blockSignals(False)
        self._populate_grid()

    def _populate_grid(self) -> None:
        from .stickers import STICKER_CATALOG, make_sticker_preview_icon

        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        query = self._search.text().strip().lower()
        if query:
            matches = [
                st
                for st in STICKER_CATALOG
                if query in st.title.lower() or query in st.keywords.lower()
            ]
        else:
            matches = [st for st in STICKER_CATALOG if st.category == self._active_cat]

        cols = 5 if self._active_cat == "stamps" and not query else 6
        btn_w = 58 if cols == 5 else 48
        btn_h = 46 if cols == 5 else 44
        icon_sz = 48 if cols == 5 else 34

        for idx, st in enumerate(matches):
            btn = QPushButton(self._grid_host)
            btn.setFixedSize(btn_w, btn_h)
            btn.setToolTip(st.title)
            btn.setIcon(make_sticker_preview_icon(st.id, icon_sz))
            btn.setIconSize(QSize(icon_sz, icon_sz))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, sid=st.id, title=st.title: self._pick(sid, title))
            self._grid.addWidget(btn, idx // cols, idx % cols)

        self._scroll.verticalScrollBar().setValue(0)

    def _pick(self, sticker_id: str, title: str) -> None:
        self.hide()
        self.sticker_selected.emit(sticker_id, title)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        event.accept()
