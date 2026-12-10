"""Interactive multi-monitor capture overlay with Lightshot-style floating toolbars."""

from __future__ import annotations

import math
from typing import Dict, List, Optional

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .annotations import (
    Annotation,
    annotation_visual_rect,
    draw_annotation,
    draw_spotlights,
    hit_test_annotation,
    render_annotated_image,
    translate_annotation,
)
from .beautify import BEAUTIFY_PRESETS, apply_beautify
from .capture import DesktopSnapshot
from .config import AppConfig
from .i18n import tr
from .icons import make_tool_icon
from .overlay_popovers import (
    PALETTE_COLORS,
    InlineColorPopover,
    ShapePickerPopover,
    StickerPickerPopover,
    make_shape_preview_icon,
)
from .theme import build_toolbar_qss
from .watermark import apply_watermark

STROKE_WIDTHS = [2, 4, 7, 12]

TOOLBAR_QSS = """
QFrame#FloatingBar {
    background-color: rgba(18, 22, 34, 238);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px;
}
QPushButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: #E2E8F0;
    padding: 0px;
}
QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.10);
    border: 1px solid rgba(255, 255, 255, 0.08);
}
QPushButton:pressed {
    background-color: rgba(255, 255, 255, 0.16);
}
QPushButton:checked {
    background-color: rgba(99, 102, 241, 0.35);
    border: 1px solid rgba(129, 140, 248, 0.85);
}
QPushButton#PrimaryAction {
    background-color: #6366F1;
    border: 1px solid rgba(165, 180, 252, 0.45);
    color: #FFFFFF;
    font-family: "Segoe UI";
    font-size: 12px;
    font-weight: 600;
    padding: 0px 10px;
}
QPushButton#PrimaryAction:hover {
    background-color: #4F46E5;
}
QPushButton#CloseAction:hover {
    background-color: rgba(239, 68, 68, 0.28);
    border: 1px solid rgba(248, 113, 113, 0.55);
}
QFrame#BarSep {
    background-color: rgba(255, 255, 255, 0.12);
    border: none;
}
"""


def _add_shadow(widget: QWidget) -> None:
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(24)
    shadow.setOffset(0, 6)
    shadow.setColor(QColor(0, 0, 0, 150))
    widget.setGraphicsEffect(shadow)


class ThicknessPopover(QFrame):
    width_selected = Signal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("FloatingBar")
        self.setStyleSheet(TOOLBAR_QSS)
        _add_shadow(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        for w in STROKE_WIDTHS:
            btn = QPushButton(self)
            btn.setFixedSize(28, 28)
            btn.setToolTip(f"Толщина: {w} px")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            dot = max(4, min(14, w + 3))
            btn.setText("●")
            btn.setStyleSheet(
                f"QPushButton {{ font-size: {dot}px; color: #E2E8F0; border-radius: 8px; }}"
                f"QPushButton:hover {{ background-color: rgba(255,255,255,0.14); }}"
            )
            btn.clicked.connect(lambda checked=False, val=w: self._pick(val))
            layout.addWidget(btn)

        self.adjustSize()
        self.hide()

    def _pick(self, w: int) -> None:
        self.hide()
        self.width_selected.emit(w)


class BeautifyPopover(QFrame):
    """Floating preset & slider picker for Studio Beautify gradient backgrounds."""

    preset_selected = Signal(bool, str)  # (enabled, preset_key)
    params_changed = Signal(int, int, int)  # (padding, radius, shadow)

    def __init__(self, padding: int, radius: int, shadow: int, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("FloatingBar")
        self.setStyleSheet(
            TOOLBAR_QSS
            + """
            QLabel { color: #CBD5E1; font-family: "Segoe UI"; font-size: 11px; }
            QSlider::groove:horizontal { height: 4px; background: rgba(255,255,255,0.12); border-radius: 2px; }
            QSlider::sub-page:horizontal { background: #818CF8; border-radius: 2px; }
            QSlider::handle:horizontal { background: #FFFFFF; border: 2px solid #6366F1; width: 12px; height: 12px; margin: -5px 0; border-radius: 6px; }
            """
        )
        _add_shadow(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 9, 10, 9)
        root.setSpacing(8)

        # Row 1: Off + 6 gradient presets
        row = QHBoxLayout()
        row.setSpacing(6)
        off_btn = QPushButton("Выкл", self)
        off_btn.setFixedHeight(26)
        off_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        off_btn.setStyleSheet(
            "QPushButton { font-size: 11px; padding: 0 8px; background: rgba(255,255,255,0.08); "
            "border-radius: 6px; color: #CBD5E1; }"
            "QPushButton:hover { background: rgba(255,255,255,0.18); color: #FFFFFF; }"
        )
        off_btn.clicked.connect(lambda: self._pick(False, ""))
        row.addWidget(off_btn)

        for key, (label, stops) in BEAUTIFY_PRESETS.items():
            btn = QPushButton(self)
            btn.setFixedSize(26, 26)
            btn.setToolTip(f"Фон: {label}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                f"QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                f"stop:0 {stops[0]}, stop:0.5 {stops[1]}, stop:1 {stops[2]}); "
                f"border-radius: 13px; border: 2px solid rgba(255,255,255,0.32); }}"
                f"QPushButton:hover {{ border: 2px solid #FFFFFF; }}"
            )
            btn.clicked.connect(lambda checked=False, k=key: self._pick(True, k))
            row.addWidget(btn)
        root.addLayout(row)

        # Sliders: Padding, Radius, Shadow
        self._pad_slider = self._add_slider(root, "Отступ", 16, 96, padding)
        self._rad_slider = self._add_slider(root, "Скругление", 0, 28, radius)
        self._shd_slider = self._add_slider(root, "Тень", 0, 100, shadow)

        self.adjustSize()
        self.hide()

    def _add_slider(self, parent_lay: QVBoxLayout, name: str, lo: int, hi: int, val: int) -> QSlider:
        r = QHBoxLayout()
        r.setSpacing(8)
        lbl = QLabel(name, self)
        lbl.setFixedWidth(68)
        s = QSlider(Qt.Orientation.Horizontal, self)
        s.setRange(lo, hi)
        s.setValue(max(lo, min(hi, int(val))))
        s.setFixedWidth(135)
        val_lbl = QLabel(str(s.value()), self)
        val_lbl.setFixedWidth(26)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        s.valueChanged.connect(lambda v, vl=val_lbl: (vl.setText(str(v)), self._emit_params()))
        r.addWidget(lbl)
        r.addWidget(s)
        r.addWidget(val_lbl)
        parent_lay.addLayout(r)
        return s

    def _emit_params(self) -> None:
        self.params_changed.emit(
            int(self._pad_slider.value()),
            int(self._rad_slider.value()),
            int(self._shd_slider.value()),
        )

    def _pick(self, enabled: bool, key: str) -> None:
        self.preset_selected.emit(enabled, key)
        if not enabled:
            self.hide()


class CaptureOverlay(QWidget):
    """Fullscreen multi-monitor capture overlay inspired by Lightshot with modern UI."""

    copy_requested = Signal(QImage)
    save_as_requested = Signal(QImage)
    quick_save_requested = Signal(QImage)
    print_requested = Signal(QImage)
    pin_requested = Signal(QImage, QPoint)
    ocr_requested = Signal(QImage)
    qr_requested = Signal(QImage)
    record_requested = Signal(QRect)
    scroll_requested = Signal(QRect)
    closed = Signal()

    HANDLE_SIZE = 8
    HANDLE_HIT = 12

    def __init__(
        self,
        snapshot: DesktopSnapshot,
        config: AppConfig,
        window_rects: Optional[List[QRect]] = None,
        initial_selection: Optional[QRect] = None,
        allow_record: bool = True,
    ) -> None:
        super().__init__(None)
        self._snapshot = snapshot
        self._config = config
        self._bg_image = snapshot.pixmap.toImage()
        self._window_rects: List[QRect] = window_rects or []
        self._hovered_window_rect = QRect()
        self._allow_record = allow_record

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(snapshot.virtual_rect)

        # Selection state
        self._selection = QRect(initial_selection) if initial_selection is not None else QRect()
        self._drag_mode: Optional[str] = None  # "select" | "move" | "resize_*" | "draw" | "move_annotation"
        self._drag_origin = QPoint()
        self._selection_before_drag = QRect()
        self._cursor_pos = self.mapFromGlobal(QCursor.pos())

        # Annotation state
        self._active_tool: Optional[str] = None
        self._active_shape_kind: str = "rect"
        self._active_sticker_id: str = "stamp_top_secret"
        self._sticker_size: int = 92
        self._active_color = QColor(config.last_color)
        self._stroke_width = int(config.last_stroke_width)
        self._font_size = int(config.last_font_size)
        self._fill_mode: bool = False
        self._arrow_reversed: bool = False
        self._can_invert_last_arrow: bool = False
        self._annotations: List[Annotation] = []
        self._redo_stack: List[Annotation] = []
        self._current_annotation: Optional[Annotation] = None
        self._selected_annotation: Optional[Annotation] = None
        self._move_ann_last_pos = QPointF()

        # Beautify studio mode state
        self._beautify_enabled: bool = False
        self._beautify_preset: str = config.beautify_preset or "indigo"
        self._beautify_padding: int = int(config.beautify_padding)
        self._beautify_radius: int = int(config.beautify_radius)
        self._beautify_shadow: int = int(config.beautify_shadow)

        # Transient HUD message (e.g. brush size change)
        self._hud_text = ""
        self._hud_timer = QTimer(self)
        self._hud_timer.setSingleShot(True)
        self._hud_timer.timeout.connect(self._clear_hud)

        # Inline text editor
        self._text_editor: Optional[QLineEdit] = None
        self._text_anchor = QPointF()

        # Floating toolbars & popovers
        self._tokens = config.theme()
        self._toolbar_qss = build_toolbar_qss(self._tokens)
        self._tool_buttons: Dict[str, QPushButton] = {}
        self._build_toolbars()
        self._color_popover = InlineColorPopover(
            self._active_color,
            list(config.recent_colors or []),
            self._tokens,
            self,
        )
        self._color_popover.color_selected.connect(self._on_color_changed)
        self._color_popover.size_changed.connect(self._reposition_color_popover)
        self._shape_popover = ShapePickerPopover(self._active_shape_kind, self._tokens, self)
        self._shape_popover.shape_selected.connect(self._on_shape_selected)
        self._sticker_popover: Optional[StickerPickerPopover] = None  # Lazy-built on first click
        self._thickness_popover = ThicknessPopover(self)
        self._thickness_popover.setStyleSheet(self._toolbar_qss)
        self._thickness_popover.width_selected.connect(self._on_width_changed)
        self._beautify_popover = BeautifyPopover(
            self._beautify_padding,
            self._beautify_radius,
            self._beautify_shadow,
            self,
        )
        self._beautify_popover.preset_selected.connect(self._on_beautify_selected)
        self._beautify_popover.params_changed.connect(self._on_beautify_params_changed)

        self.setCursor(Qt.CursorShape.CrossCursor)
        if not self._selection.isEmpty():
            QTimer.singleShot(0, self._position_toolbars)

    def _build_toolbars(self) -> None:
        # 1. Compact 2-Column Drawing Toolbar
        self._draw_bar = QFrame(self)
        self._draw_bar.setObjectName("FloatingBar")
        self._draw_bar.setStyleSheet(self._toolbar_qss)
        _add_shadow(self._draw_bar)

        glay = QGridLayout(self._draw_bar)
        glay.setContentsMargins(6, 6, 6, 6)
        glay.setSpacing(4)

        tools = [
            ("select", "Выбрать / переместить фигуру (V) • Del — удалить"),
            ("pen", "Карандаш (1)"),
            ("line", "Линия (2)"),
            ("arrow", "Стрелка (3) • Нажатие колёсика — сменить направление"),
            ("shape", "Фигуры: 20 форм (4) • Shift — ровно • F — заливка"),
            ("ellipse", "Эллипс / Круг (5) • Shift — круг • F — заливка"),
            ("marker", "Маркер (6)"),
            ("text", "Текст (7) • F — на плашке"),
            ("blur", "Размытие / Пикселизация (8)"),
            ("step", "Нумерация шагов ① ② ③ (9)"),
            ("spotlight", "Фокус / Прожектор — затемнить всё вокруг (S)"),
            ("sticker", "Стикеры: 280+ стикеров (K) • Колёсико — размер"),
        ]
        st, acc = self._tokens.style, self._tokens.accent
        for idx, (key, tip) in enumerate(tools):
            btn = QPushButton(self._draw_bar)
            btn.setFixedSize(34, 34)
            btn.setCheckable(True)
            btn.setToolTip(tip)
            icon_key = "shapes" if key == "shape" else key
            btn.setIcon(make_tool_icon(icon_key, style=st, accent=acc))
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, t=key: self._toggle_tool(t))
            glay.addWidget(btn, idx // 2, idx % 2)
            self._tool_buttons[key] = btn

        row = (len(tools) + 1) // 2
        sep1 = QFrame(self._draw_bar)
        sep1.setObjectName("BarSep")
        sep1.setFixedHeight(1)
        glay.addWidget(sep1, row, 0, 1, 2)
        row += 1

        # Color swatch button & Fill / Badge mode toggle
        self._color_btn = QPushButton(self._draw_bar)
        self._color_btn.setFixedSize(34, 34)
        self._color_btn.setToolTip("Цвет (нажмите для выбора)")
        self._color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color_btn.clicked.connect(self._toggle_color_popover)
        self._update_color_button()
        glay.addWidget(self._color_btn, row, 0)

        self._fill_btn = QPushButton(self._draw_bar)
        self._fill_btn.setFixedSize(34, 34)
        self._fill_btn.setCheckable(True)
        self._fill_btn.setToolTip("Заливка фигур / плашка для текста (F)")
        self._fill_btn.setIcon(make_tool_icon("fill", style=st, accent=acc))
        self._fill_btn.setIconSize(QSize(19, 19))
        self._fill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fill_btn.clicked.connect(self._toggle_fill_mode)
        glay.addWidget(self._fill_btn, row, 1)
        row += 1

        # Thickness button (spans full width cleanly or left + undo/redo below)
        self._thickness_btn = QPushButton(self._draw_bar)
        self._thickness_btn.setFixedSize(72, 28)
        self._thickness_btn.setToolTip("Толщина (также можно крутить колёсико мыши)")
        self._thickness_btn.setIcon(make_tool_icon("thickness", style=st, accent=acc))
        self._thickness_btn.setIconSize(QSize(20, 20))
        self._thickness_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._thickness_btn.clicked.connect(self._toggle_thickness_popover)
        glay.addWidget(self._thickness_btn, row, 0, 1, 2)
        row += 1

        sep2 = QFrame(self._draw_bar)
        sep2.setObjectName("BarSep")
        sep2.setFixedHeight(1)
        glay.addWidget(sep2, row, 0, 1, 2)
        row += 1

        # Undo / Redo side-by-side
        self._undo_btn = QPushButton(self._draw_bar)
        self._undo_btn.setFixedSize(34, 34)
        self._undo_btn.setToolTip("Отменить (Ctrl+Z)")
        self._undo_btn.setIcon(make_tool_icon("undo", style=st, accent=acc))
        self._undo_btn.setIconSize(QSize(19, 19))
        self._undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._undo_btn.clicked.connect(self._undo)
        glay.addWidget(self._undo_btn, row, 0)

        self._redo_btn = QPushButton(self._draw_bar)
        self._redo_btn.setFixedSize(34, 34)
        self._redo_btn.setToolTip("Повторить (Ctrl+Y)")
        self._redo_btn.setIcon(make_tool_icon("redo", style=st, accent=acc))
        self._redo_btn.setIconSize(QSize(19, 19))
        self._redo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._redo_btn.clicked.connect(self._redo)
        glay.addWidget(self._redo_btn, row, 1)

        self._draw_bar.adjustSize()
        self._draw_bar.hide()

        # 2. Horizontal Action Toolbar
        self._action_bar = QFrame(self)
        self._action_bar.setObjectName("FloatingBar")
        self._action_bar.setStyleSheet(self._toolbar_qss)
        _add_shadow(self._action_bar)

        hlay = QHBoxLayout(self._action_bar)
        hlay.setContentsMargins(6, 6, 6, 6)
        hlay.setSpacing(5)

        copy_btn = QPushButton(tr("ov_copy"), self._action_bar)
        copy_btn.setObjectName("PrimaryAction")
        copy_btn.setFixedHeight(34)
        copy_btn.setToolTip("Ctrl+C / Enter")
        copy_btn.setIcon(make_tool_icon("copy", "#FFFFFF", style=st, accent=acc))
        copy_btn.setIconSize(QSize(18, 18))
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(self._emit_copy)
        hlay.addWidget(copy_btn)

        save_btn = QPushButton(self._action_bar)
        save_btn.setFixedSize(34, 34)
        save_btn.setToolTip("Сохранить как... (Ctrl+S)")
        save_btn.setIcon(make_tool_icon("save", style=st, accent=acc))
        save_btn.setIconSize(QSize(19, 19))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._emit_save_as)
        hlay.addWidget(save_btn)

        qsave_btn = QPushButton(self._action_bar)
        qsave_btn.setFixedSize(34, 34)
        qsave_btn.setToolTip("Быстро сохранить (Ctrl+D)")
        qsave_btn.setIcon(make_tool_icon("quicksave", "#FACC15", style=st, accent=acc))
        qsave_btn.setIconSize(QSize(19, 19))
        qsave_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        qsave_btn.clicked.connect(self._emit_quick_save)
        hlay.addWidget(qsave_btn)

        if self._config.enable_pin:
            pin_btn = QPushButton(self._action_bar)
            pin_btn.setFixedSize(34, 34)
            pin_btn.setToolTip("Pin (Ctrl+T)")
            pin_btn.setIcon(make_tool_icon("pin", "#38BDF8", style=st, accent=acc))
            pin_btn.setIconSize(QSize(19, 19))
            pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            pin_btn.clicked.connect(self._emit_pin)
            hlay.addWidget(pin_btn)

        if self._config.enable_ocr:
            ocr_btn = QPushButton(self._action_bar)
            ocr_btn.setFixedSize(34, 34)
            ocr_btn.setToolTip("OCR (Ctrl+O)")
            ocr_btn.setIcon(make_tool_icon("ocr", "#34D399", style=st, accent=acc))
            ocr_btn.setIconSize(QSize(19, 19))
            ocr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            ocr_btn.clicked.connect(self._emit_ocr)
            hlay.addWidget(ocr_btn)

        if self._config.enable_qr:
            qr_btn = QPushButton(self._action_bar)
            qr_btn.setFixedSize(34, 34)
            qr_btn.setToolTip("QR (Ctrl+Q)")
            qr_btn.setIcon(make_tool_icon("qr", "#FBBF24", style=st, accent=acc))
            qr_btn.setIconSize(QSize(19, 19))
            qr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            qr_btn.clicked.connect(self._emit_qr)
            hlay.addWidget(qr_btn)

        if self._allow_record and self._config.enable_scrolling:
            scroll_btn = QPushButton(self._action_bar)
            scroll_btn.setFixedSize(34, 34)
            scroll_btn.setToolTip("Скриншот с прокруткой (Ctrl+L)")
            scroll_btn.setIcon(make_tool_icon("scroll", "#60A5FA", style=st, accent=acc))
            scroll_btn.setIconSize(QSize(19, 19))
            scroll_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            scroll_btn.clicked.connect(self._emit_scroll)
            hlay.addWidget(scroll_btn)

        if self._allow_record and self._config.enable_recorder:
            rec_btn = QPushButton(self._action_bar)
            rec_btn.setFixedSize(34, 34)
            rec_btn.setToolTip("Запись экрана: MP4 / GIF / WebP / AVI (Ctrl+R)")
            rec_btn.setIcon(make_tool_icon("record", style=st, accent=acc))
            rec_btn.setIconSize(QSize(19, 19))
            rec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            rec_btn.clicked.connect(self._emit_record)
            hlay.addWidget(rec_btn)

        self._beautify_btn = QPushButton(self._action_bar)
        self._beautify_btn.setFixedSize(34, 34)
        self._beautify_btn.setCheckable(True)
        self._beautify_btn.setToolTip("Beautify (B)")
        self._beautify_btn.setIcon(make_tool_icon("beautify", "#C084FC", style=st, accent=acc))
        self._beautify_btn.setIconSize(QSize(19, 19))
        self._beautify_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._beautify_btn.clicked.connect(self._toggle_beautify_popover)
        if self._config.enable_beautify:
            hlay.addWidget(self._beautify_btn)
        else:
            self._beautify_btn.hide()

        print_btn = QPushButton(self._action_bar)
        print_btn.setFixedSize(34, 34)
        print_btn.setToolTip("Печать (Ctrl+P)")
        print_btn.setIcon(make_tool_icon("print"))
        print_btn.setIconSize(QSize(19, 19))
        print_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        print_btn.clicked.connect(self._emit_print)
        hlay.addWidget(print_btn)

        sep3 = QFrame(self._action_bar)
        sep3.setObjectName("BarSep")
        sep3.setFixedWidth(1)
        sep3.setFixedHeight(22)
        hlay.addWidget(sep3)

        close_btn = QPushButton(self._action_bar)
        close_btn.setObjectName("CloseAction")
        close_btn.setFixedSize(34, 34)
        close_btn.setToolTip("Закрыть (Esc)")
        close_btn.setIcon(make_tool_icon("close", "#F87171"))
        close_btn.setIconSize(QSize(18, 18))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        hlay.addWidget(close_btn)

        self._action_bar.adjustSize()
        self._action_bar.hide()

    def _update_color_button(self) -> None:
        hx = self._active_color.name()
        self._color_btn.setStyleSheet(
            f"QPushButton {{ background-color: transparent; border-radius: 8px; }}"
            f"QPushButton:hover {{ background-color: rgba(255,255,255,0.10); }}"
        )
        # Draw a crisp color circle icon
        from PySide6.QtGui import QIcon, QPixmap

        pm = QPixmap(40, 40)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(255, 255, 255, 210), 1.8))
        p.setBrush(QColor(hx))
        p.drawEllipse(QRectF(3.5, 3.5, 13, 13))
        p.end()
        self._color_btn.setIcon(QIcon(pm))
        self._color_btn.setIconSize(QSize(20, 20))

    def _hide_all_popovers(self) -> None:
        self._color_popover.hide()
        self._shape_popover.hide()
        if self._sticker_popover is not None:
            self._sticker_popover.hide()
        self._thickness_popover.hide()
        self._beautify_popover.hide()

    def _position_side_popover(self, popover: QWidget, anchor_btn: QPushButton) -> None:
        bar_geo = self._draw_bar.geometry()
        pw = popover.width()
        ph = popover.height()
        # Clamp within the monitor containing the draw bar
        screen = QGuiApplication.screenAt(self.mapToGlobal(bar_geo.center())) or QGuiApplication.primaryScreen()
        if screen is not None:
            sg = screen.geometry()
            bounds = QRect(self.mapFromGlobal(sg.topLeft()), sg.size())
        else:
            bounds = self.rect()

        x = bar_geo.left() - pw - 8
        if x < bounds.left() + 8:
            x = bar_geo.right() + 8
        x = max(bounds.left() + 8, min(bounds.right() - pw - 8, x))
        y = bar_geo.top() + anchor_btn.y() - 4
        y = max(bounds.top() + 8, min(bounds.bottom() - ph - 8, y))
        popover.move(x, y)

    def _toggle_tool(self, tool: str) -> None:
        self._commit_text_editor()
        was_shape_open = self._shape_popover.isVisible()
        was_sticker_open = self._sticker_popover is not None and self._sticker_popover.isVisible()
        self._hide_all_popovers()

        if tool == "shape":
            self._active_tool = "shape"
            self._selected_annotation = None
            for key, btn in self._tool_buttons.items():
                btn.setChecked(key == "shape")
            if not was_shape_open:
                self._shape_popover.set_selected_shape(self._active_shape_kind)
                self._position_side_popover(self._shape_popover, self._tool_buttons["shape"])
                self._shape_popover.show()
                self._shape_popover.raise_()
            self._update_cursor(self._cursor_pos)
            self.update()
            return

        if tool == "sticker":
            self._active_tool = "sticker"
            self._selected_annotation = None
            for key, btn in self._tool_buttons.items():
                btn.setChecked(key == "sticker")
            if self._sticker_popover is None:
                self._sticker_popover = StickerPickerPopover(self._tokens, self)
                self._sticker_popover.sticker_selected.connect(self._on_sticker_selected)
            if not was_sticker_open:
                self._position_side_popover(self._sticker_popover, self._tool_buttons["sticker"])
                self._sticker_popover.show()
                self._sticker_popover.raise_()
            self._update_cursor(self._cursor_pos)
            self.update()
            return

        if self._active_tool == tool:
            self._active_tool = None
        else:
            self._active_tool = tool

        if self._active_tool != "select":
            self._selected_annotation = None

        for key, btn in self._tool_buttons.items():
            btn.setChecked(key == self._active_tool)
        self._update_cursor(self._cursor_pos)
        self.update()

    def _on_shape_selected(self, shape_kind: str, title: str) -> None:
        self._active_shape_kind = shape_kind
        self._active_tool = "shape"
        for key, btn in self._tool_buttons.items():
            btn.setChecked(key == "shape")
        glyph_col = (
            "#00F0FF"
            if self._tokens.style == "cyberpunk"
            else ("#FCE3A6" if self._tokens.style == "steampunk" else "#E2E8F0")
        )
        self._tool_buttons["shape"].setIcon(make_shape_preview_icon(shape_kind, glyph_col, 20))
        self._tool_buttons["shape"].setToolTip(f"Фигура: {title} (нажмите для выбора из 20 форм)")
        self._show_hud(f"Фигура: {title}")
        self.setFocus()
        self._update_cursor(self._cursor_pos)
        self.update()

    def _on_sticker_selected(self, sticker_id: str, title: str) -> None:
        self._active_sticker_id = sticker_id
        self._active_tool = "sticker"
        for key, btn in self._tool_buttons.items():
            btn.setChecked(key == "sticker")
        self._show_hud(f"Стикер: {title} • Колёсико — размер")
        self.setFocus()
        self._update_cursor(self._cursor_pos)
        self.update()

    def _toggle_beautify_popover(self) -> None:
        self._color_popover.hide()
        self._shape_popover.hide()
        if self._sticker_popover is not None:
            self._sticker_popover.hide()
        self._thickness_popover.hide()
        # Sync button check state to actual beautify_enabled while popover is open
        self._beautify_btn.setChecked(self._beautify_enabled)
        if self._beautify_popover.isVisible():
            self._beautify_popover.hide()
            return
        bar_geo = self._action_bar.geometry()
        pw = self._beautify_popover.width()
        ph = self._beautify_popover.height()
        x = bar_geo.left() + self._beautify_btn.x() - pw // 2 + 17
        x = max(8, min(self.width() - pw - 8, x))
        y = bar_geo.top() - ph - 8
        if y < 8:
            y = bar_geo.bottom() + 8
        self._beautify_popover.move(x, y)
        self._beautify_popover.show()
        self._beautify_popover.raise_()

    def _on_beautify_selected(self, enabled: bool, preset_key: str) -> None:
        self._beautify_enabled = enabled
        if enabled and preset_key:
            self._beautify_preset = preset_key
            self._config.beautify_preset = preset_key
            self._config.save()
            name = BEAUTIFY_PRESETS.get(preset_key, ("Индиго", []))[0]
            self._show_hud(f"Студийный фон: {name}")
        else:
            self._show_hud("Студийный фон выключен")
        self._beautify_btn.setChecked(self._beautify_enabled)
        self._position_toolbars()
        self.update()

    def _toggle_fill_mode(self) -> None:
        self._fill_mode = not self._fill_mode
        self._fill_btn.setChecked(self._fill_mode)
        self._show_hud("Режим: заливка / плашка ВКЛ" if self._fill_mode else "Режим: контур (обычный)")
        if self._text_editor is not None:
            self._style_text_editor()

    def _on_beautify_params_changed(self, padding: int, radius: int, shadow: int) -> None:
        self._beautify_padding = padding
        self._beautify_radius = radius
        self._beautify_shadow = shadow
        self._config.beautify_padding = padding
        self._config.beautify_radius = radius
        self._config.beautify_shadow = shadow
        self._config.save()
        if not self._beautify_enabled:
            self._beautify_enabled = True
            self._beautify_btn.setChecked(True)
        self._position_toolbars()
        self.update()

    def _beautify_visual_pad(self) -> int:
        if not self._beautify_enabled or self._selection.isEmpty():
            return 0
        return max(10, min(64, int(round(self._beautify_padding / max(1.0, self._snapshot.dpr * 0.7)))))

    def _reposition_color_popover(self) -> None:
        if self._color_popover.isVisible():
            self._position_side_popover(self._color_popover, self._color_btn)

    def _toggle_color_popover(self) -> None:
        was_visible = self._color_popover.isVisible()
        self._hide_all_popovers()
        if was_visible:
            return
        self._color_popover.set_current_color(self._active_color)
        self._position_side_popover(self._color_popover, self._color_btn)
        self._color_popover.show()
        self._color_popover.raise_()

    def _toggle_thickness_popover(self) -> None:
        was_visible = self._thickness_popover.isVisible()
        self._hide_all_popovers()
        if was_visible:
            return
        self._position_side_popover(self._thickness_popover, self._thickness_btn)
        self._thickness_popover.show()
        self._thickness_popover.raise_()

    def _on_color_changed(self, color: QColor) -> None:
        self._active_color = color
        self._config.last_color = color.name()
        self._config.recent_colors = self._color_popover.recent_colors()
        self._config.save()
        self._update_color_button()
        if self._selected_annotation is not None:
            self._selected_annotation.color = QColor(color)
            self.update()
        if self._text_editor is not None:
            self._style_text_editor()
        self._show_hud(f"Цвет: {color.name().upper()}")
        self.setFocus()

    def _on_width_changed(self, width: int) -> None:
        self._stroke_width = max(1, min(32, width))
        self._config.last_stroke_width = self._stroke_width
        self._config.save()
        self._show_hud(f"Толщина: {self._stroke_width} px")

    def _show_hud(self, text: str) -> None:
        self._hud_text = text
        self._hud_timer.start(1100)
        self.update()

    def _clear_hud(self) -> None:
        self._hud_text = ""
        self.update()

    def _undo(self) -> None:
        self._commit_text_editor()
        if self._annotations:
            removed = self._annotations.pop()
            if removed is self._selected_annotation:
                self._selected_annotation = None
            self._redo_stack.append(removed)
            self._can_invert_last_arrow = False
            self.update()

    def _redo(self) -> None:
        self._commit_text_editor()
        if self._redo_stack:
            self._annotations.append(self._redo_stack.pop())
            self._can_invert_last_arrow = False
            self.update()

    def _delete_selected_annotation(self) -> None:
        if self._selected_annotation is not None and self._selected_annotation in self._annotations:
            self._annotations.remove(self._selected_annotation)
            self._redo_stack.append(self._selected_annotation)
            self._selected_annotation = None
            self._can_invert_last_arrow = False
            self._show_hud("Фигура удалена")
            self.update()

    def _next_step_number(self) -> int:
        nums = [a.step_number for a in self._annotations if a.tool == "step"]
        return (max(nums) + 1) if nums else 1

    def _copy_hex_under_cursor(self) -> None:
        dpr = self._snapshot.dpr
        px = max(0, min(self._bg_image.width() - 1, int(round(self._cursor_pos.x() * dpr))))
        py = max(0, min(self._bg_image.height() - 1, int(round(self._cursor_pos.y() * dpr))))
        hex_str = QColor(self._bg_image.pixel(px, py)).name().upper()
        QApplication.clipboard().setText(hex_str)
        self._show_hud(f"Цвет {hex_str} скопирован!")

    def _position_toolbars(self) -> None:
        if self._selection.width() < 8 or self._selection.height() < 8:
            self._draw_bar.hide()
            self._action_bar.hide()
            self._hide_all_popovers()
            return

        pad = self._beautify_visual_pad()
        sel = self._selection.adjusted(-pad, -pad, pad, pad) if pad else self._selection
        gap = 10

        # Find the monitor bounds containing the center of the selection
        center_global = self.mapToGlobal(sel.center())
        screen = QGuiApplication.screenAt(center_global) or QGuiApplication.primaryScreen()
        if screen is not None:
            sg = screen.geometry()
            bounds = QRect(self.mapFromGlobal(sg.topLeft()), sg.size())
        else:
            bounds = self.rect()

        # Action bar (horizontal) — below selection, right-aligned
        aw, ah = self._action_bar.width(), self._action_bar.height()
        ax = sel.right() - aw + 1
        ay = sel.bottom() + gap
        if ay + ah > bounds.bottom() - 8:
            ay = sel.top() - ah - gap
        if ay < bounds.top() + 8:
            ay = sel.bottom() - ah - 10
        ax = max(bounds.left() + 8, min(bounds.right() - aw - 8, ax))
        self._action_bar.move(ax, ay)
        self._action_bar.show()
        self._action_bar.raise_()

        # Drawing bar (vertical) — to the right of selection, aligned to bottom or top
        dw, dh = self._draw_bar.width(), self._draw_bar.height()
        dx = sel.right() + gap
        dy = sel.bottom() - dh + 1
        if dx + dw > bounds.right() - 8:
            dx = sel.left() - dw - gap
        if dx < bounds.left() + 8:
            dx = sel.right() - dw - 10
        dy = max(bounds.top() + 8, min(bounds.bottom() - dh - 8, dy))

        # Avoid overlapping action bar if both had to tuck inside
        draw_rect = QRect(dx, dy, dw, dh)
        act_rect = QRect(ax, ay, aw, ah)
        if draw_rect.intersects(act_rect):
            dy = max(bounds.top() + 8, ay - dh - gap)
        self._draw_bar.move(dx, dy)
        self._draw_bar.show()
        self._draw_bar.raise_()

    # --- Resize Handle Helpers ---
    def _handle_rects(self) -> Dict[str, QRect]:
        if self._selection.isEmpty():
            return {}
        r = self._selection
        cx = r.center().x()
        cy = r.center().y()
        hs = self.HANDLE_HIT
        half = hs // 2
        pts = {
            "tl": QPoint(r.left(), r.top()),
            "tm": QPoint(cx, r.top()),
            "tr": QPoint(r.right(), r.top()),
            "ml": QPoint(r.left(), cy),
            "mr": QPoint(r.right(), cy),
            "bl": QPoint(r.left(), r.bottom()),
            "bm": QPoint(cx, r.bottom()),
            "br": QPoint(r.right(), r.bottom()),
        }
        return {k: QRect(p.x() - half, p.y() - half, hs, hs) for k, p in pts.items()}

    def _hit_test_handle(self, pos: QPoint) -> Optional[str]:
        for name, rect in self._handle_rects().items():
            if rect.contains(pos):
                return name
        return None

    def _update_cursor(self, pos: QPoint) -> None:
        if not self._selection.isEmpty():
            handle = self._hit_test_handle(pos)
            if handle in ("tl", "br"):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
                return
            if handle in ("tr", "bl"):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
                return
            if handle in ("tm", "bm"):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
                return
            if handle in ("ml", "mr"):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
                return
            if self._selection.contains(pos):
                if self._active_tool == "select":
                    hit = self._hit_test_any_annotation(pos)
                    self.setCursor(
                        Qt.CursorShape.OpenHandCursor if hit is not None else Qt.CursorShape.ArrowCursor
                    )
                elif self._active_tool == "text":
                    self.setCursor(Qt.CursorShape.IBeamCursor)
                elif self._active_tool is not None:
                    self.setCursor(Qt.CursorShape.CrossCursor)
                else:
                    self.setCursor(Qt.CursorShape.SizeAllCursor)
                return
        self.setCursor(Qt.CursorShape.CrossCursor)

    # --- Inline Text Editor ---
    def _start_text_editor(self, pos: QPoint) -> None:
        self._commit_text_editor()
        self._text_anchor = QPointF(pos)
        editor = QLineEdit(self)
        editor.setPlaceholderText("Введите текст...")
        editor.setMinimumWidth(140)
        editor.returnPressed.connect(self._commit_text_editor)
        self._text_editor = editor
        self._style_text_editor()
        editor.move(pos.x(), pos.y() - int(self._font_size * 1.1))
        editor.show()
        editor.setFocus()

    def _style_text_editor(self) -> None:
        if self._text_editor is None:
            return
        font = QFont("Segoe UI", self._font_size, QFont.Weight.DemiBold)
        self._text_editor.setFont(font)
        col = self._active_color.name()
        self._text_editor.setStyleSheet(
            f"QLineEdit {{ background: rgba(15, 23, 42, 165); color: {col}; "
            f"border: 1px dashed rgba(129, 140, 248, 0.9); border-radius: 6px; padding: 2px 6px; }}"
        )
        self._text_editor.adjustSize()
        self._text_editor.resize(max(180, self._text_editor.width() + 40), self._text_editor.height() + 4)

    def _commit_text_editor(self) -> None:
        if self._text_editor is None:
            return
        text = self._text_editor.text().strip()
        editor = self._text_editor
        self._text_editor = None
        editor.deleteLater()
        if text:
            ann = Annotation(
                tool="text",
                color=QColor(self._active_color),
                width=self._stroke_width,
                points=[self._text_anchor],
                text=text,
                font_size=self._font_size,
                filled=self._fill_mode,
            )
            self._annotations.append(ann)
            self._redo_stack.clear()
            self._can_invert_last_arrow = False
            self.update()
        self.setFocus()

    # --- Arrow Middle-Click Helpers ---
    @staticmethod
    def _point_to_segment_distance(p: QPointF, a: QPointF, b: QPointF) -> float:
        dx = b.x() - a.x()
        dy = b.y() - a.y()
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq < 1e-6:
            return math.hypot(p.x() - a.x(), p.y() - a.y())
        t = max(0.0, min(1.0, ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / seg_len_sq))
        proj_x = a.x() + t * dx
        proj_y = a.y() + t * dy
        return math.hypot(p.x() - proj_x, p.y() - proj_y)

    def _hit_test_any_annotation(self, pos: QPoint) -> Optional[Annotation]:
        pt = QPointF(pos)
        for ann in reversed(self._annotations):
            if hit_test_annotation(ann, pt):
                return ann
        return None

    def _hit_test_arrow(self, pos: QPoint) -> Optional[Annotation]:
        pt = QPointF(pos)
        for ann in reversed(self._annotations):
            if ann.tool == "arrow" and len(ann.points) >= 2:
                dist = self._point_to_segment_distance(pt, ann.points[0], ann.points[-1])
                threshold = max(12.0, ann.width * 2.6)
                if dist <= threshold:
                    return ann
        return None

    def _handle_middle_click(self, pos: QPoint) -> None:
        # 1. Actively dragging an arrow right now -> flip live + remember mode
        if (
            self._drag_mode == "draw"
            and self._current_annotation is not None
            and self._current_annotation.tool == "arrow"
        ):
            self._current_annotation.reversed = not self._current_annotation.reversed
            self._arrow_reversed = self._current_annotation.reversed
            label = (
                "Стрелка: от конца к началу"
                if self._arrow_reversed
                else "Стрелка: от начала к концу"
            )
            self._show_hud(label)
            self.update()
            return

        # 2. Directly clicked on an existing placed arrow -> invert that arrow
        hit_arrow = self._hit_test_arrow(pos)
        if hit_arrow is not None:
            hit_arrow.reversed = not hit_arrow.reversed
            self._show_hud("Направление стрелки инвертировано")
            self.update()
            return

        # 3. Last action was placing an arrow and nothing else changed -> invert it from anywhere
        if (
            self._can_invert_last_arrow
            and self._annotations
            and self._annotations[-1].tool == "arrow"
        ):
            self._annotations[-1].reversed = not self._annotations[-1].reversed
            self._show_hud("Направление стрелки инвертировано")
            self.update()
            return

        # 4. Otherwise -> toggle direction mode for upcoming arrows
        self._arrow_reversed = not self._arrow_reversed
        label = (
            "Режим стрелки: от конца к началу"
            if self._arrow_reversed
            else "Режим стрелки: от начала к концу"
        )
        self._show_hud(label)
        self.update()

    # --- Mouse & Wheel Events ---
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._handle_middle_click(event.position().toPoint())
            return

        if event.button() == Qt.MouseButton.RightButton:
            if self._active_tool is not None:
                self._toggle_tool(self._active_tool)
            else:
                self.close()
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        self._hide_all_popovers()
        pos = event.position().toPoint()
        self._cursor_pos = pos

        if self._text_editor is not None:
            self._commit_text_editor()

        # Check resize handles first (even when tool is selected)
        if not self._selection.isEmpty():
            handle = self._hit_test_handle(pos)
            if handle:
                self._drag_mode = f"resize_{handle}"
                self._can_invert_last_arrow = False
                self._drag_origin = pos
                self._selection_before_drag = QRect(self._selection)
                self._draw_bar.hide()
                self._action_bar.hide()
                return

            # Inside selection -> select/move annotation, draw, or move selection
            if self._selection.contains(pos):
                if self._active_tool == "select":
                    hit = self._hit_test_any_annotation(pos)
                    self._selected_annotation = hit
                    if hit is not None:
                        self._drag_mode = "move_annotation"
                        self._move_ann_last_pos = QPointF(pos)
                        self._can_invert_last_arrow = False
                        self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    self.update()
                    return
                if self._active_tool == "step":
                    ann = Annotation(
                        tool="step",
                        color=QColor(self._active_color),
                        width=self._stroke_width,
                        points=[QPointF(pos)],
                        step_number=self._next_step_number(),
                    )
                    self._annotations.append(ann)
                    self._redo_stack.clear()
                    self._can_invert_last_arrow = False
                    self.update()
                    return
                if self._active_tool == "text":
                    self._start_text_editor(pos)
                    return
                if self._active_tool is not None:
                    self._drag_mode = "draw"
                    self._current_annotation = Annotation(
                        tool=self._active_tool,
                        color=QColor(self._active_color),
                        width=self._stroke_width,
                        points=[QPointF(pos)],
                        reversed=self._arrow_reversed if self._active_tool == "arrow" else False,
                        filled=self._fill_mode if self._active_tool in ("rect", "ellipse", "shape") else False,
                        shape_kind=self._active_shape_kind if self._active_tool == "shape" else self._active_tool,
                        sticker_id=self._active_sticker_id if self._active_tool == "sticker" else "",
                    )
                    self.update()
                    return
                # Move selection
                self._drag_mode = "move"
                self._can_invert_last_arrow = False
                self._drag_origin = pos
                self._selection_before_drag = QRect(self._selection)
                self._draw_bar.hide()
                self._action_bar.hide()
                return

        # Start fresh selection
        self._annotations.clear()
        self._redo_stack.clear()
        self._selected_annotation = None
        self._can_invert_last_arrow = False
        self._drag_mode = "select"
        self._drag_origin = pos
        self._selection = QRect(pos, pos)
        self._draw_bar.hide()
        self._action_bar.hide()
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        self._cursor_pos = pos

        if self._drag_mode is None:
            if self._selection.isEmpty() and self._config.smart_window_snap and self._window_rects:
                found = QRect()
                for wr in self._window_rects:
                    if wr.contains(pos):
                        found = wr
                        break
                self._hovered_window_rect = found
            else:
                self._hovered_window_rect = QRect()
            self._update_cursor(pos)
            self.update()
            return

        if self._drag_mode == "move_annotation" and self._selected_annotation is not None:
            curr = QPointF(pos)
            delta = curr - self._move_ann_last_pos
            self._move_ann_last_pos = curr
            translate_annotation(self._selected_annotation, delta)
            self.update()
            return

        if self._drag_mode == "select":
            self._selection = QRect(self._drag_origin, pos).normalized()
            self.update()
            return

        if self._drag_mode == "move":
            delta = pos - self._drag_origin
            new_rect = self._selection_before_drag.translated(delta)
            # Clamp inside overlay
            if new_rect.left() < 0:
                new_rect.moveLeft(0)
            if new_rect.top() < 0:
                new_rect.moveTop(0)
            if new_rect.right() > self.width() - 1:
                new_rect.moveRight(self.width() - 1)
            if new_rect.bottom() > self.height() - 1:
                new_rect.moveBottom(self.height() - 1)
            self._selection = new_rect
            self.update()
            return

        if self._drag_mode.startswith("resize_"):
            handle = self._drag_mode.split("_", 1)[1]
            r = QRect(self._selection_before_drag)
            if "l" in handle:
                r.setLeft(pos.x())
            if "r" in handle:
                r.setRight(pos.x())
            if "t" in handle:
                r.setTop(pos.y())
            if "b" in handle:
                r.setBottom(pos.y())
            self._selection = r.normalized()
            self.update()
            return

        if self._drag_mode == "draw" and self._current_annotation is not None:
            pt = QPointF(
                max(self._selection.left(), min(self._selection.right(), pos.x())),
                max(self._selection.top(), min(self._selection.bottom(), pos.y())),
            )
            tool = self._current_annotation.tool
            if tool in ("pen", "marker"):
                self._current_annotation.points.append(pt)
            else:
                # Snap line/arrow to 45 deg or shapes/stickers to 1:1 when Shift is held
                if tool in ("line", "arrow") and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                    p0 = self._current_annotation.points[0]
                    dx, dy = pt.x() - p0.x(), pt.y() - p0.y()
                    dist = math.hypot(dx, dy)
                    ang = round(math.atan2(dy, dx) / (math.pi / 4)) * (math.pi / 4)
                    pt = QPointF(p0.x() + math.cos(ang) * dist, p0.y() + math.sin(ang) * dist)
                elif tool in ("rect", "ellipse", "shape", "sticker") and (
                    event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                ):
                    p0 = self._current_annotation.points[0]
                    dx, dy = pt.x() - p0.x(), pt.y() - p0.y()
                    side = max(abs(dx), abs(dy))
                    pt = QPointF(
                        p0.x() + (side if dx >= 0 else -side),
                        p0.y() + (side if dy >= 0 else -side),
                    )
                if len(self._current_annotation.points) == 1:
                    self._current_annotation.points.append(pt)
                else:
                    self._current_annotation.points[1] = pt
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        mode = self._drag_mode
        self._drag_mode = None

        if mode == "move_annotation":
            self._update_cursor(event.position().toPoint())
            self.update()
            return

        if mode == "draw" and self._current_annotation is not None:
            ann = self._current_annotation
            self._current_annotation = None
            if ann.tool == "sticker":
                # Single click stamps sticker at preview size; drag uses the exact drawn box
                box = (
                    QRectF(ann.points[0], ann.points[-1]).normalized()
                    if len(ann.points) >= 2
                    else QRectF()
                )
                if box.width() < 12 or box.height() < 12:
                    r = self._sticker_default_rect(ann.points[0], ann.sticker_id)
                    ann.points = [r.topLeft(), r.bottomRight()]
                self._annotations.append(ann)
                self._redo_stack.clear()
                self._can_invert_last_arrow = False
            elif len(ann.points) >= 2 or ann.tool in ("pen", "marker"):
                self._annotations.append(ann)
                self._redo_stack.clear()
                self._can_invert_last_arrow = ann.tool == "arrow"
            self.update()
            return

        if mode in ("select", "move") or (mode and mode.startswith("resize_")):
            if mode == "select" and (self._selection.width() < 5 or self._selection.height() < 5):
                # Smart Window Snap on single click without dragging!
                if self._config.smart_window_snap and not self._hovered_window_rect.isEmpty():
                    self._selection = QRect(self._hovered_window_rect)
                    self._hovered_window_rect = QRect()
                else:
                    self._selection = QRect()
            elif self._selection.width() < 5 or self._selection.height() < 5:
                self._selection = QRect()
            if not self._selection.isEmpty():
                self._remember_last_region()
            self._position_toolbars()
            self.update()

    def _remember_last_region(self) -> None:
        if not self._allow_record or self._selection.isEmpty():
            return
        self._config.last_region = [
            self._selection.x(),
            self._selection.y(),
            self._selection.width(),
            self._selection.height(),
        ]
        self._config.save()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._active_tool is None
            and not self._selection.isEmpty()
            and self._selection.contains(event.position().toPoint())
        ):
            self._emit_copy()

    def _sticker_default_rect(self, center: QPointF, sticker_id: str) -> QRectF:
        from .stickers import get_sticker

        st = get_sticker(sticker_id)
        s = float(self._sticker_size)
        if st is not None and (
            st.kind in ("stamp", "badge") or (st.kind == "special" and st.payload in ("glasses", "censor_bar", "ribbon"))
        ):
            w, h = s * 1.65, s * 0.92
        else:
            w, h = s, s
        return QRectF(center.x() - w / 2.0, center.y() - h / 2.0, w, h)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = 1 if event.angleDelta().y() > 0 else -1
        if self._active_tool == "sticker":
            self._sticker_size = max(32, min(260, self._sticker_size + delta * 12))
            self._show_hud(f"Размер стикера: {self._sticker_size} px")
            self.update()
        elif self._active_tool == "text":
            self._font_size = max(10, min(72, self._font_size + delta * 2))
            self._config.last_font_size = self._font_size
            self._config.save()
            if self._text_editor is not None:
                self._style_text_editor()
            self._show_hud(f"Размер шрифта: {self._font_size} pt")
        else:
            self._stroke_width = max(1, min(32, self._stroke_width + delta))
            self._config.last_stroke_width = self._stroke_width
            self._config.save()
            self._show_hud(f"Толщина: {self._stroke_width} px")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        mods = event.modifiers()

        if key == Qt.Key.Key_Escape:
            if self._text_editor is not None:
                self._text_editor.deleteLater()
                self._text_editor = None
                self.setFocus()
                return
            if (
                self._color_popover.isVisible()
                or self._shape_popover.isVisible()
                or (self._sticker_popover is not None and self._sticker_popover.isVisible())
                or self._thickness_popover.isVisible()
                or self._beautify_popover.isVisible()
            ):
                self._hide_all_popovers()
                self.setFocus()
                return
            if self._selected_annotation is not None:
                self._selected_annotation = None
                self.update()
                return
            if self._active_tool is not None:
                self._toggle_tool(self._active_tool)
                return
            self.close()
            return

        focused = QApplication.focusWidget()
        if isinstance(focused, QLineEdit):
            super().keyPressEvent(event)
            return

        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        vk = int(event.nativeVirtualKey())

        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self._selected_annotation is not None:
            self._delete_selected_annotation()
            return

        if ctrl and (key == Qt.Key.Key_C or vk == ord("C")):
            self._emit_copy()
        elif ctrl and (key == Qt.Key.Key_S or vk == ord("S")):
            self._emit_save_as()
        elif ctrl and (key == Qt.Key.Key_D or vk == ord("D")):
            self._emit_quick_save()
        elif ctrl and (key == Qt.Key.Key_P or vk == ord("P")):
            self._emit_print()
        elif ctrl and (key == Qt.Key.Key_T or vk == ord("T")):
            self._emit_pin()
        elif ctrl and (key == Qt.Key.Key_O or vk == ord("O")):
            self._emit_ocr()
        elif ctrl and (key == Qt.Key.Key_Q or vk == ord("Q")):
            self._emit_qr()
        elif ctrl and (key == Qt.Key.Key_R or vk == ord("R")) and self._allow_record and self._config.enable_recorder:
            self._emit_record()
        elif ctrl and (key == Qt.Key.Key_L or vk == ord("L")) and self._allow_record and self._config.enable_scrolling:
            self._emit_scroll()
        elif ctrl and (key == Qt.Key.Key_Z or vk == ord("Z")):
            if shift:
                self._redo()
            else:
                self._undo()
        elif ctrl and (key == Qt.Key.Key_Y or vk == ord("Y")):
            self._redo()
        elif ctrl and (key == Qt.Key.Key_A or vk == ord("A")):
            # Select full monitor where cursor is
            screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
            if screen:
                sg = screen.geometry()
                self._selection = QRect(self.mapFromGlobal(sg.topLeft()), sg.size())
            else:
                self._selection = self.rect()
            self._position_toolbars()
            self.update()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not self._selection.isEmpty():
                self._emit_copy()
        elif not ctrl:
            # 'C' copies HEX pixel color under cursor (works on RU and EN layout via vk)
            if key == Qt.Key.Key_C or vk == ord("C"):
                self._copy_hex_under_cursor()
                return
            if (key == Qt.Key.Key_B or vk == ord("B")) and not self._selection.isEmpty():
                self._on_beautify_selected(not self._beautify_enabled, self._beautify_preset)
                return
            if (key == Qt.Key.Key_V or vk == ord("V")) and not self._selection.isEmpty():
                self._toggle_tool("select")
                return
            if (key == Qt.Key.Key_F or vk == ord("F")) and not self._selection.isEmpty():
                self._toggle_fill_mode()
                return
            if (key == Qt.Key.Key_S or vk == ord("S")) and not self._selection.isEmpty():
                self._toggle_tool("spotlight")
                return
            if (key == Qt.Key.Key_K or vk == ord("K")) and not self._selection.isEmpty():
                self._toggle_tool("sticker")
                return
            num_tools = {
                Qt.Key.Key_0: "select",
                Qt.Key.Key_1: "pen",
                Qt.Key.Key_2: "line",
                Qt.Key.Key_3: "arrow",
                Qt.Key.Key_4: "shape",
                Qt.Key.Key_5: "ellipse",
                Qt.Key.Key_6: "marker",
                Qt.Key.Key_7: "text",
                Qt.Key.Key_8: "blur",
                Qt.Key.Key_9: "step",
            }
            if key in num_tools and not self._selection.isEmpty():
                self._toggle_tool(num_tools[key])

    # --- Output Actions ---
    def _build_result_image(self, allow_beautify: bool = True) -> QImage:
        self._commit_text_editor()
        if self._selection.isEmpty():
            return QImage()
        img = render_annotated_image(
            self._snapshot.pixmap,
            self._selection,
            self._annotations,
            self._snapshot.dpr,
        )
        if allow_beautify and self._config.enable_watermark and not img.isNull():
            img = apply_watermark(
                img,
                self._config.watermark_text,
                self._config.watermark_position,
                self._config.watermark_opacity,
            )
        if allow_beautify and self._beautify_enabled and self._config.enable_beautify and not img.isNull():
            img = apply_beautify(
                img,
                preset_key=self._beautify_preset,
                padding=self._beautify_padding,
                corner_radius=self._beautify_radius,
                shadow_strength=self._beautify_shadow,
            )
        return img

    def _emit_copy(self) -> None:
        img = self._build_result_image()
        if not img.isNull():
            self.hide()
            self.copy_requested.emit(img)
            self.close()

    def _emit_save_as(self) -> None:
        img = self._build_result_image()
        if not img.isNull():
            self.hide()
            self.save_as_requested.emit(img)
            self.close()

    def _emit_quick_save(self) -> None:
        img = self._build_result_image()
        if not img.isNull():
            self.hide()
            self.quick_save_requested.emit(img)
            self.close()

    def _emit_print(self) -> None:
        img = self._build_result_image()
        if not img.isNull():
            self.hide()
            self.print_requested.emit(img)
            self.close()

    def _emit_pin(self) -> None:
        img = self._build_result_image()
        if not img.isNull():
            top_left_global = self.mapToGlobal(self._selection.topLeft())
            self.hide()
            self.pin_requested.emit(img, top_left_global)
            self.close()

    def _emit_ocr(self) -> None:
        # OCR always runs on the clean un-beautified image for max accuracy
        img = self._build_result_image(allow_beautify=False)
        if not img.isNull():
            self.hide()
            self.ocr_requested.emit(img)
            self.close()

    def _emit_qr(self) -> None:
        img = self._build_result_image(allow_beautify=False)
        if not img.isNull():
            self.hide()
            self.qr_requested.emit(img)
            self.close()

    def _emit_record(self) -> None:
        if not self._allow_record or self._selection.isEmpty():
            return
        self._remember_last_region()
        global_rect = QRect(self.mapToGlobal(self._selection.topLeft()), self._selection.size())
        self.hide()
        self.record_requested.emit(global_rect)
        self.close()

    def _emit_scroll(self) -> None:
        if not self._allow_record or self._selection.isEmpty():
            return
        self._remember_last_region()
        global_rect = QRect(self.mapToGlobal(self._selection.topLeft()), self._selection.size())
        self.hide()
        self.scroll_requested.emit(global_rect)
        self.close()

    def closeEvent(self, event) -> None:
        self.closed.emit()
        super().closeEvent(event)

    # --- Painting ---
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 1. Original desktop snapshot
        p.drawPixmap(self.rect(), self._snapshot.pixmap)

        # 2. Dimmed scrim outside selection
        scrim = QColor(10, 14, 24, 125)
        if self._selection.isEmpty():
            if self._config.smart_window_snap and not self._hovered_window_rect.isEmpty():
                snap_path = QPainterPath()
                snap_path.addRect(QRectF(self.rect()))
                snap_path.addRect(QRectF(self._hovered_window_rect))
                snap_path.setFillRule(Qt.FillRule.OddEvenFill)
                p.fillPath(snap_path, scrim)
                p.setPen(QPen(QColor("#38BDF8"), 2.2))
                p.setBrush(QColor(56, 189, 248, 22))
                p.drawRect(QRectF(self._hovered_window_rect).adjusted(1, 1, -1, -1))
            else:
                p.fillRect(self.rect(), scrim)
            self._paint_crosshair_and_hint(p)
            if self._config.show_magnifier:
                self._paint_magnifier(p, self._cursor_pos)
            if self._hud_text:
                self._paint_hud_pill(p, self._hud_text)
            p.end()
            return

        # Cut out selection (or live Beautify studio frame) using EvenOdd path
        b_pad = self._beautify_visual_pad()
        outer_frame = QRectF(self._selection).adjusted(-b_pad, -b_pad, b_pad, b_pad)

        dim_path = QPainterPath()
        dim_path.addRect(QRectF(self.rect()))
        dim_path.addRect(outer_frame)
        dim_path.setFillRule(Qt.FillRule.OddEvenFill)
        p.fillPath(dim_path, scrim)

        # 2b. Live Studio Beautify gradient frame + rounded card preview
        if self._beautify_enabled and b_pad > 0:
            _, stops = BEAUTIFY_PRESETS.get(self._beautify_preset, BEAUTIFY_PRESETS["indigo"])
            grad = QLinearGradient(outer_frame.topLeft(), outer_frame.bottomRight())
            grad.setColorAt(0.0, QColor(stops[0]))
            grad.setColorAt(0.5, QColor(stops[1]))
            grad.setColorAt(1.0, QColor(stops[2]))
            p.fillRect(outer_frame, QBrush(grad))

            glow = QRadialGradient(
                QPointF(outer_frame.left() + outer_frame.width() * 0.2, outer_frame.top() + outer_frame.height() * 0.15),
                max(outer_frame.width(), outer_frame.height()) * 0.75,
            )
            glow.setColorAt(0.0, QColor(255, 255, 255, 48))
            glow.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillRect(outer_frame, QBrush(glow))

            card_rect = QRectF(self._selection)
            radius = float(self._beautify_radius)
            shadow_k = max(0.0, min(1.0, self._beautify_shadow / 100.0))

            # Soft drop shadow under the screenshot card
            if shadow_k > 0.01:
                p.setPen(Qt.PenStyle.NoPen)
                for oy, spread, base_alpha in ((10, 11, 28), (6, 7, 36), (3, 3, 46)):
                    alpha = max(1, min(255, int(round(base_alpha * shadow_k))))
                    s_rect = card_rect.adjusted(-spread, -spread + oy, spread, spread + oy)
                    p.setBrush(QColor(10, 12, 24, alpha))
                    p.drawRoundedRect(s_rect, radius + spread * 0.4, radius + spread * 0.4)

            # Rounded screenshot image + annotations clipped inside the rounded card
            p.save()
            card_clip = QPainterPath()
            card_clip.addRoundedRect(card_rect, radius, radius)
            p.setClipPath(card_clip)
            dpr = self._snapshot.dpr
            src_px = QRectF(
                card_rect.x() * dpr,
                card_rect.y() * dpr,
                card_rect.width() * dpr,
                card_rect.height() * dpr,
            )
            p.drawPixmap(card_rect, self._snapshot.pixmap, src_px)
            all_anns = self._annotations + ([self._current_annotation] if self._current_annotation else [])
            draw_spotlights(p, card_rect, all_anns)
            for ann in all_anns:
                if ann.tool != "spotlight":
                    draw_annotation(p, ann, source_pixmap=self._snapshot.pixmap, dpr=dpr)
            self._paint_sticker_ghost(p)
            if self._selected_annotation is not None:
                srect = annotation_visual_rect(self._selected_annotation)
                if not srect.isEmpty():
                    p.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.DashLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(srect, 4.0, 4.0)
            p.restore()

            # Subtle glass rim on card + crisp border on studio frame
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(card_rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1.5))
            p.drawRect(outer_frame.adjusted(0.5, 0.5, -0.5, -0.5))
        else:
            # 3. Normal mode: annotations clipped to selection
            p.save()
            p.setClipRect(self._selection)
            all_anns = self._annotations + ([self._current_annotation] if self._current_annotation else [])
            draw_spotlights(p, QRectF(self._selection), all_anns)
            for ann in all_anns:
                if ann.tool != "spotlight":
                    draw_annotation(p, ann, source_pixmap=self._snapshot.pixmap, dpr=self._snapshot.dpr)
            self._paint_sticker_ghost(p)
            if self._selected_annotation is not None:
                srect = annotation_visual_rect(self._selected_annotation)
                if not srect.isEmpty():
                    p.setPen(QPen(QColor("#38BDF8"), 1.5, Qt.PenStyle.DashLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(srect, 4.0, 4.0)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#38BDF8"))
                    for corner in (srect.topLeft(), srect.topRight(), srect.bottomLeft(), srect.bottomRight()):
                        p.drawEllipse(corner, 3.0, 3.0)
            p.restore()

            # 4. Style-specific Selection Border!
            st = self._tokens.style
            acc = QColor(self._tokens.accent)
            srect = QRectF(self._selection).adjusted(0.5, 0.5, -0.5, -0.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            if st == "cyberpunk":
                p.setPen(QPen(acc, 1.8))
                p.drawRect(srect)
                # Electric yellow HUD corner targeting L-brackets!
                p.setPen(QPen(QColor("#FCEE0A"), 3.0))
                b = min(18.0, srect.width() * 0.25, srect.height() * 0.25)
                p.drawLine(srect.topLeft(), srect.topLeft() + QPointF(b, 0))
                p.drawLine(srect.topLeft(), srect.topLeft() + QPointF(0, b))
                p.drawLine(srect.topRight(), srect.topRight() + QPointF(-b, 0))
                p.drawLine(srect.topRight(), srect.topRight() + QPointF(0, b))
                p.drawLine(srect.bottomLeft(), srect.bottomLeft() + QPointF(b, 0))
                p.drawLine(srect.bottomLeft(), srect.bottomLeft() + QPointF(0, -b))
                p.drawLine(srect.bottomRight(), srect.bottomRight() + QPointF(-b, 0))
                p.drawLine(srect.bottomRight(), srect.bottomRight() + QPointF(0, -b))
            elif st == "steampunk":
                # Ornate double-line antique brass frame!
                p.setPen(QPen(QColor("#D99B43"), 2.4))
                p.drawRect(srect)
                p.setPen(QPen(QColor("#FCE3A6"), 1.0))
                p.drawRect(srect.adjusted(-3.0, -3.0, 3.0, 3.0))
            elif st == "glass":
                p.setPen(QPen(QColor(255, 255, 255, 225), 2.2))
                p.drawRect(srect)
            elif st == "skeuo":
                p.setPen(QPen(QColor("#CBD5E1"), 2.4))
                p.drawRect(srect)
                p.setPen(QPen(QColor("#0F172A"), 1.0))
                p.drawRect(srect.adjusted(2.0, 2.0, -2.0, -2.0))
            else:
                p.setPen(QPen(acc, 2.0))
                p.drawRect(srect)

        # 5. Style-specific Resize handles (when not actively dragging a new selection)
        if self._drag_mode != "select":
            st = self._tokens.style
            acc = QColor(self._tokens.accent)
            for _, hrect in self._handle_rects().items():
                c = QPointF(hrect.center())
                if st == "cyberpunk":
                    p.setPen(QPen(QColor("#FCEE0A"), 1.6))
                    p.setBrush(QColor("#070812"))
                    p.drawRect(QRectF(c.x() - 4.0, c.y() - 4.0, 8.0, 8.0))
                elif st == "steampunk":
                    p.setPen(QPen(QColor("#5C300A"), 1.5))
                    p.setBrush(QColor("#FCE3A6"))
                    p.drawEllipse(c, 4.6, 4.6)
                elif st == "skeuo":
                    p.setPen(QPen(QColor("#334155"), 1.6))
                    p.setBrush(QColor("#E2E8F0"))
                    p.drawEllipse(c, 4.6, 4.6)
                else:
                    p.setPen(QPen(acc, 1.8))
                    p.setBrush(QColor("#FFFFFF"))
                    p.drawEllipse(c, 4.2, 4.2)

        # 6. Floating dimension badge (W x H px)
        self._paint_dimension_badge(p)

        # 7. Magnifier while actively selecting or resizing
        if self._config.show_magnifier and (
            self._drag_mode == "select" or (self._drag_mode and self._drag_mode.startswith("resize_"))
        ):
            self._paint_magnifier(p, self._cursor_pos)

        # 8. Transient HUD pill (e.g. stroke thickness)
        if self._hud_text:
            self._paint_hud_pill(p, self._hud_text)

        p.end()

    def _paint_sticker_ghost(self, p: QPainter) -> None:
        if (
            self._active_tool == "sticker"
            and self._active_sticker_id
            and self._drag_mode is None
            and self._selection.contains(self._cursor_pos)
            and (self._sticker_popover is None or not self._sticker_popover.isVisible())
        ):
            from .stickers import draw_sticker

            p.save()
            p.setOpacity(0.68)
            ghost_r = self._sticker_default_rect(QPointF(self._cursor_pos), self._active_sticker_id)
            draw_sticker(p, self._active_sticker_id, ghost_r)
            p.restore()

    def _paint_crosshair_and_hint(self, p: QPainter) -> None:
        cx, cy = self._cursor_pos.x(), self._cursor_pos.y()
        pen = QPen(QColor(129, 140, 248, 120), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawLine(cx, 0, cx, self.height())
        p.drawLine(0, cy, self.width(), cy)

        if not self._config.show_hint_pill:
            return

        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            sg = screen.geometry()
            srect = QRect(self.mapFromGlobal(sg.topLeft()), sg.size())
        else:
            srect = self.rect()

        text = tr("ov_hint")
        font = QFont("Segoe UI", 11, QFont.Weight.Medium)
        p.setFont(font)
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text)
        th = fm.height()

        pill_w = tw + 36
        pill_h = th + 20
        pill = QRectF(
            srect.center().x() - pill_w / 2,
            srect.top() + 36,
            pill_w,
            pill_h,
        )
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(QColor(18, 22, 34, 225))
        p.drawRoundedRect(pill, pill_h / 2, pill_h / 2)

        p.setPen(QColor("#F1F5F9"))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)

    def _paint_dimension_badge(self, p: QPainter) -> None:
        dpr = self._snapshot.dpr
        pw = int(round(self._selection.width() * dpr))
        ph = int(round(self._selection.height() * dpr))
        label = f"{pw} × {ph} px"
        if self._beautify_enabled:
            bname = BEAUTIFY_PRESETS.get(self._beautify_preset, ("Фон", []))[0]
            label += f"  •  ✨ {bname}"

        font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        p.setFont(font)
        fm = p.fontMetrics()
        bw = fm.horizontalAdvance(label) + 18
        bh = fm.height() + 10

        pad = self._beautify_visual_pad()
        bx = self._selection.left() - pad
        by = self._selection.top() - pad - bh - 8
        if by < 8:
            by = self._selection.top() + 8
            bx = self._selection.left() + 8

        rect = QRectF(bx, by, bw, bh)
        st = self._tokens.style
        br, bg, bb = self._tokens.toolbar_bg_rgba
        b_border = QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#E5B45C") if st == "steampunk" else QColor(255, 255, 255, 75))
        p.setPen(QPen(b_border, 1.2))
        p.setBrush(QColor(br, bg, bb, 232))
        rad = 2.0 if st == "cyberpunk" else (10.0 if st == "glass" else 7.0)
        p.drawRoundedRect(rect, rad, rad)

        p.setPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#FCE3A6") if st == "steampunk" else QColor("#E2E8F0")))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def _paint_hud_pill(self, p: QPainter, text: str) -> None:
        font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        p.setFont(font)
        fm = p.fontMetrics()
        w = fm.horizontalAdvance(text) + 28
        h = fm.height() + 14
        if not self._selection.isEmpty():
            cx = self._selection.center().x()
            cy = self._selection.center().y()
        else:
            screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
            if screen:
                sg = screen.geometry()
                srect = QRect(self.mapFromGlobal(sg.topLeft()), sg.size())
                cx, cy = srect.center().x(), srect.top() + 92
            else:
                cx, cy = self.rect().center().x(), 92
        rect = QRectF(cx - w / 2, cy - h / 2, w, h)
        p.setPen(QPen(QColor(129, 140, 248, 160), 1))
        p.setBrush(QColor(18, 22, 34, 235))
        p.drawRoundedRect(rect, h / 2, h / 2)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _paint_magnifier(self, p: QPainter, pos: QPoint) -> None:
        box_w, box_h = 132, 132
        info_h = 38
        total_h = box_h + info_h
        offset_x, offset_y = 22, 22

        mx = pos.x() + offset_x
        my = pos.y() + offset_y
        if mx + box_w > self.width() - 8:
            mx = pos.x() - box_w - offset_x
        if my + total_h > self.height() - 8:
            my = pos.y() - total_h - offset_y

        dpr = self._snapshot.dpr
        px = max(0, min(self._bg_image.width() - 1, int(round(pos.x() * dpr))))
        py = max(0, min(self._bg_image.height() - 1, int(round(pos.y() * dpr))))

        # Extract 25x25 pixel patch around cursor
        half = 12
        patch_rect = QRect(px - half, py - half, half * 2 + 1, half * 2 + 1)
        patch = self._bg_image.copy(patch_rect)

        outer = QRectF(mx, my, box_w, total_h)
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(outer, 12, 12)
        p.setClipPath(clip)

        # Zoomed pixels
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRectF(mx, my, box_w, box_h), patch)

        # Center crosshair inside magnifier
        mid_x = mx + box_w / 2
        mid_y = my + box_h / 2
        p.setPen(QPen(QColor(99, 102, 241, 210), 1.5))
        p.drawLine(QPointF(mx, mid_y), QPointF(mx + box_w, mid_y))
        p.drawLine(QPointF(mid_x, my), QPointF(mid_x, my + box_h))
        p.setPen(QPen(QColor("#FFFFFF"), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(mid_x - 3, mid_y - 3, 6, 6))

        # Bottom info strip (coordinates + HEX color)
        info_rect = QRectF(mx, my + box_h, box_w, info_h)
        p.fillRect(info_rect, QColor(15, 20, 32, 242))

        pixel_col = QColor(self._bg_image.pixel(px, py))
        hex_str = pixel_col.name().upper()

        # Color swatch dot
        p.setPen(QPen(QColor(255, 255, 255, 160), 1))
        p.setBrush(pixel_col)
        p.drawRoundedRect(QRectF(mx + 10, my + box_h + 10, 16, 16), 4, 4)

        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        p.setPen(QColor("#F8FAFC"))
        p.drawText(QRectF(mx + 32, my + box_h + 4, box_w - 36, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{hex_str} [C]")
        p.setFont(QFont("Consolas", 8))
        p.setPen(QColor("#94A3B8"))
        p.drawText(QRectF(mx + 32, my + box_h + 19, box_w - 36, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{px}, {py}")

        p.restore()

        # Outer border
        p.setPen(QPen(QColor(255, 255, 255, 55), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(outer, 12, 12)
