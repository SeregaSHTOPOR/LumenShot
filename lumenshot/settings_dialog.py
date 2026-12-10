"""Modern themed Settings dialog with 5 styles, 20 accents, 20 languages, feature toggles & hotkey recorder."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, APP_VERSION
from .autostart import is_autostart_enabled
from .config import AppConfig, get_default_save_dir
from .hotkeys import normalize_hotkey, vk_to_key_name
from .i18n import LANGUAGES, tr
from .icons import create_app_icon, create_app_pixmap
from .theme import ACCENT_COLORS, STYLE_KEYS, build_dialog_qss, get_theme_tokens

QT_KEY_TO_NAME: Dict[int, str] = {
    Qt.Key.Key_Print: "PrintScreen",
    Qt.Key.Key_SysReq: "PrintScreen",
    Qt.Key.Key_Pause: "Pause",
    Qt.Key.Key_ScrollLock: "ScrollLock",
    Qt.Key.Key_Insert: "Insert",
    Qt.Key.Key_Delete: "Delete",
    Qt.Key.Key_Home: "Home",
    Qt.Key.Key_End: "End",
    Qt.Key.Key_PageUp: "PageUp",
    Qt.Key.Key_PageDown: "PageDown",
    Qt.Key.Key_Space: "Space",
    Qt.Key.Key_Tab: "Tab",
    Qt.Key.Key_Return: "Enter",
    Qt.Key.Key_Enter: "Enter",
    Qt.Key.Key_Backspace: "Backspace",
    Qt.Key.Key_Up: "Up",
    Qt.Key.Key_Down: "Down",
    Qt.Key.Key_Left: "Left",
    Qt.Key.Key_Right: "Right",
    Qt.Key.Key_QuoteLeft: "`",
    Qt.Key.Key_AsciiTilde: "`",
    Qt.Key.Key_Minus: "-",
    Qt.Key.Key_Equal: "=",
    Qt.Key.Key_BracketLeft: "[",
    Qt.Key.Key_BracketRight: "]",
    Qt.Key.Key_Semicolon: ";",
    Qt.Key.Key_Apostrophe: "'",
    Qt.Key.Key_Comma: ",",
    Qt.Key.Key_Period: ".",
    Qt.Key.Key_Slash: "/",
    Qt.Key.Key_Backslash: "\\",
}
for _i in range(1, 25):
    QT_KEY_TO_NAME[getattr(Qt.Key, f"Key_F{_i}")] = f"F{_i}"

MODIFIER_KEYS = {
    Qt.Key.Key_Control,
    Qt.Key.Key_Shift,
    Qt.Key.Key_Alt,
    Qt.Key.Key_Meta,
    Qt.Key.Key_AltGr,
}

MODIFIER_VKS = {0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C}


class ModernCheckBox(QCheckBox):
    """Style-transformed checkbox drawing a bespoke frame + accent checkmark for all 5 styles."""

    def __init__(
        self,
        text: str,
        accent_hex: str = "#6366F1",
        parent: Optional[QWidget] = None,
        style_name: str = "modern",
    ) -> None:
        super().__init__(text, parent)
        self._accent = QColor(accent_hex)
        self._style_name = style_name
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(25)

    def set_accent(self, accent_hex: str, style_name: Optional[str] = None) -> None:
        self._accent = QColor(accent_hex)
        if style_name is not None:
            self._style_name = style_name
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        box_size = 18
        box_y = (self.height() - box_size) / 2.0
        box_rect = QRectF(1.0, box_y, box_size, box_size)

        checked = self.isChecked()
        hovered = self.underMouse()
        acc = self._accent
        st = self._style_name

        if st == "cyberpunk":
            bg = QColor(acc.red(), acc.green(), acc.blue(), 48 if checked else 14)
            border = QColor("#FCEE0A") if checked else QColor(acc.red(), acc.green(), acc.blue(), 170)
            p.setPen(QPen(border, 1.5))
            p.setBrush(bg)
            p.drawRect(box_rect)
            check_col = QColor("#FCEE0A")
        elif st == "steampunk":
            bg = QColor(64, 42, 20, 220) if checked else QColor(24, 16, 10, 220)
            border = QColor("#FCE3A6") if checked else QColor("#B47A32")
            p.setPen(QPen(border, 1.6))
            p.setBrush(bg)
            p.drawRoundedRect(box_rect, 2.5, 2.5)
            check_col = QColor("#FCE3A6")
        elif st == "skeuo":
            # Deep inset recessed 3D hardware well
            p.setPen(QPen(QColor(0, 0, 0, 190), 1.6))
            p.setBrush(QColor("#1A1D24"))
            p.drawRoundedRect(box_rect, 4.0, 4.0)
            p.setPen(QPen(QColor(255, 255, 255, 65), 1.0))
            p.drawLine(box_rect.bottomLeft() + QPointF(2, 0.5), box_rect.bottomRight() + QPointF(-2, 0.5))
            check_col = acc
        elif st == "glass":
            # Luminous liquid-glass bubble
            bg = QColor(acc.red(), acc.green(), acc.blue(), 65) if checked else QColor(255, 255, 255, 34)
            border = QColor(255, 255, 255, 200) if checked else QColor(255, 255, 255, 110)
            p.setPen(QPen(border, 1.4))
            p.setBrush(bg)
            p.drawRoundedRect(box_rect, 7.5, 7.5)
            check_col = QColor("#FFFFFF")
        else:
            bg = QColor(acc.red(), acc.green(), acc.blue(), 42 if not hovered else 64) if checked else QColor(11, 15, 25, 200)
            border = acc if checked else QColor(255, 255, 255, 115 if hovered else 65)
            p.setPen(QPen(border, 1.5))
            p.setBrush(bg)
            p.drawRoundedRect(box_rect, 5.0, 5.0)
            check_col = acc

        if checked:
            check_pen = QPen(
                check_col,
                2.3,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.SquareCap if st == "cyberpunk" else Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.MiterJoin if st == "cyberpunk" else Qt.PenJoinStyle.RoundJoin,
            )
            p.setPen(check_pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            path = QPainterPath()
            path.moveTo(box_rect.left() + 4.3, box_rect.top() + 9.4)
            path.lineTo(box_rect.left() + 7.8, box_rect.top() + 12.8)
            path.lineTo(box_rect.left() + 13.8, box_rect.top() + 5.6)
            p.drawPath(path)

        text_rect = QRectF(box_size + 11.0, 0.0, self.width() - box_size - 12.0, self.height())
        text_col = QColor("#F6EAD7") if st == "steampunk" else (QColor("#FFFFFF") if hovered else QColor("#E2E8F0"))
        p.setPen(text_col)
        p.setFont(self.font())
        p.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self.text(),
        )
        p.end()


class HotkeyRecorder(QLineEdit):
    """Interactive input box that captures any key combination on any keyboard layout."""

    hotkey_changed = Signal(str)

    def __init__(self, initial: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._recording = False
        self._value = normalize_hotkey(initial)
        self.setReadOnly(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPlaceholderText("...")
        self.setText(self._value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hotkey(self) -> str:
        return self._value

    def set_hotkey(self, value: str) -> None:
        self._value = normalize_hotkey(value)
        self._recording = False
        self.setText(self._value)
        self._update_style()
        self.hotkey_changed.emit(self._value)

    def _update_style(self) -> None:
        if self._recording:
            self.setStyleSheet(
                "QLineEdit { background-color: rgba(99, 102, 241, 0.20); "
                "border: 1.5px solid #818CF8; color: #FFFFFF; font-weight: 600; }"
            )
        else:
            self.setStyleSheet("")

    def mousePressEvent(self, event) -> None:
        super().mousePressEvent(event)
        self._recording = True
        self.setText("...")
        self._update_style()
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._recording:
            self._recording = False
            self.setText(self._value)
            self._update_style()

    def event(self, event: QEvent) -> bool:
        if self._recording and event.type() == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if self._recording and event.type() == QEvent.Type.KeyPress:
            self._capture_key_event(event)  # type: ignore[arg-type]
            event.accept()
            return True
        return super().event(event)

    def _modifier_parts(self, mods: Qt.KeyboardModifier) -> list[str]:
        parts: list[str] = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("Alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("Shift")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("Win")
        return parts

    def _capture_key_event(self, event: QKeyEvent) -> bool:
        key = event.key()
        vk = int(event.nativeVirtualKey())

        if key == Qt.Key.Key_Escape or vk == 0x1B:
            self._recording = False
            self.setText(self._value)
            self._update_style()
            self.clearFocus()
            return True

        parts = self._modifier_parts(event.modifiers())
        if key in MODIFIER_KEYS or vk in MODIFIER_VKS:
            self.setText("+".join(parts) + "+..." if parts else "...")
            return True

        key_name = vk_to_key_name(vk) if vk else None
        if key_name is None:
            key_name = QT_KEY_TO_NAME.get(key)
        if key_name is None:
            if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
                key_name = chr(key)
            elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
                key_name = chr(key)
            else:
                return True

        parts.append(key_name)
        combo = normalize_hotkey("+".join(parts))
        if combo:
            self._value = combo
            self._recording = False
            self.setText(self._value)
            self._update_style()
            self.hotkey_changed.emit(self._value)
            self.clearFocus()
        return True

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self._recording:
            self._capture_key_event(event)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        vk = int(event.nativeVirtualKey())
        if self._recording and (
            event.key() in (Qt.Key.Key_Print, Qt.Key.Key_SysReq) or vk == 0x2C
        ):
            self._capture_key_event(event)
            event.accept()
            return
        super().keyReleaseEvent(event)


class SettingsDialog(QDialog):
    """Main modern Settings dialog with live theme/accent preview and full feature control."""

    settings_applied = Signal()

    def __init__(
        self,
        config: AppConfig,
        hotkey_statuses: Dict[str, Tuple[bool, str]],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._hotkey_statuses = hotkey_statuses
        self._selected_style = config.ui_style
        self._selected_accent = config.accent_color
        self._checkboxes: List[ModernCheckBox] = []
        self._accent_buttons: Dict[str, QPushButton] = {}

        self.setWindowTitle(f"{tr('settings_title')} — {APP_NAME}")
        self.setWindowIcon(create_app_icon())
        self.setFixedSize(620, 575)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Header
        header = QHBoxLayout()
        header.setSpacing(12)
        self._logo = QLabel(self)
        self._logo.setPixmap(create_app_pixmap(40, style=self._selected_style, accent=self._selected_accent))
        header.addWidget(self._logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_lbl = QLabel(APP_NAME, self)
        title_lbl.setObjectName("Title")
        badge = QLabel(f"v{APP_VERSION}", self)
        badge.setObjectName("Badge")
        title_row.addWidget(title_lbl)
        title_row.addWidget(badge)
        title_row.addStretch()
        sub = QLabel(tr("app_subtitle"), self)
        sub.setObjectName("Muted")
        title_col.addLayout(title_row)
        title_col.addWidget(sub)
        header.addLayout(title_col)
        header.addStretch()
        root.addLayout(header)

        # 5 Tabs
        self._tabs = QTabWidget(self)
        self._tabs.addTab(self._build_general_tab(), tr("tab_general"))
        self._tabs.addTab(self._build_appearance_tab(), tr("tab_appearance"))
        self._tabs.addTab(self._build_features_tab(), tr("tab_features"))
        self._tabs.addTab(self._build_hotkeys_tab(), tr("tab_hotkeys"))
        self._tabs.addTab(self._build_saving_tab(), tr("tab_saving"))
        root.addWidget(self._tabs, 1)

        # Footer
        footer = QHBoxLayout()
        footer.addStretch()
        cancel_btn = QPushButton(tr("btn_cancel"), self)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton(tr("btn_save"), self)
        save_btn.setObjectName("Primary")
        save_btn.clicked.connect(self._apply_and_close)
        footer.addWidget(cancel_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

        self._apply_live_theme()

    def _make_cb(self, text: str, checked: bool, parent: QWidget) -> ModernCheckBox:
        cb = ModernCheckBox(text, self._selected_accent, parent)
        cb.setChecked(checked)
        self._checkboxes.append(cb)
        return cb

    def _apply_live_theme(self) -> None:
        tokens = get_theme_tokens(
            self._selected_style,
            self._selected_accent,
            int(self._opacity_slider.value()) if hasattr(self, "_opacity_slider") else self._config.tool_opacity,
        )
        self.setStyleSheet(build_dialog_qss(tokens))
        self.setWindowIcon(create_app_icon(self._selected_style, self._selected_accent))
        if hasattr(self, "_logo"):
            self._logo.setPixmap(create_app_pixmap(40, style=self._selected_style, accent=self._selected_accent))
        for cb in self._checkboxes:
            cb.set_accent(self._selected_accent, self._selected_style)
        for hx, btn in self._accent_buttons.items():
            sel = hx.upper() == self._selected_accent.upper()
            border = "2.5px solid #FFFFFF" if sel else "1.5px solid rgba(255,255,255,0.28)"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border-radius: 13px; border: {border}; padding: 0; }}"
                f"QPushButton:hover {{ border: 2.5px solid #FFFFFF; }}"
            )

    def _build_general_tab(self) -> QWidget:
        tab = QWidget(self)
        lay = QVBoxLayout(tab)
        lay.setSpacing(12)

        # Language selector (20 languages)
        lang_row = QHBoxLayout()
        lang_row.addWidget(QLabel(tr("lbl_language"), tab))
        lang_row.addStretch()
        self._lang_combo = QComboBox(tab)
        self._lang_combo.setMinimumWidth(210)
        for code, native in LANGUAGES:
            self._lang_combo.addItem(native, code)
        idx = self._lang_combo.findData(self._config.language)
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)
        lang_row.addWidget(self._lang_combo)
        lay.addLayout(lang_row)

        self._autostart_cb = self._make_cb(
            tr("cb_autostart"), is_autostart_enabled() or self._config.autostart, tab
        )
        lay.addWidget(self._autostart_cb)

        self._notify_cb = self._make_cb(tr("cb_notifications"), self._config.show_notifications, tab)
        lay.addWidget(self._notify_cb)

        # Tray click behavior
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("lbl_tray_click"), tab))
        row.addStretch()
        self._tray_action_combo = QComboBox(tab)
        self._tray_action_combo.addItem(tr("tray_region"), "capture")
        self._tray_action_combo.addItem(tr("settings_title"), "settings")
        tidx = self._tray_action_combo.findData(self._config.tray_click_action)
        if tidx >= 0:
            self._tray_action_combo.setCurrentIndex(tidx)
        row.addWidget(self._tray_action_combo)
        lay.addLayout(row)

        lay.addStretch()
        return tab

    def _build_appearance_tab(self) -> QWidget:
        tab = QWidget(self)
        lay = QVBoxLayout(tab)
        lay.setSpacing(14)

        # 5 Visual Styles
        st_row = QHBoxLayout()
        st_row.addWidget(QLabel(tr("lbl_style"), tab))
        st_row.addStretch()
        self._style_combo = QComboBox(tab)
        self._style_combo.setMinimumWidth(240)
        for sk in STYLE_KEYS:
            self._style_combo.addItem(tr(f"style_{sk}"), sk)
        sidx = self._style_combo.findData(self._selected_style)
        if sidx >= 0:
            self._style_combo.setCurrentIndex(sidx)
        self._style_combo.currentIndexChanged.connect(self._on_style_changed)
        st_row.addWidget(self._style_combo)
        lay.addLayout(st_row)

        # 20 Accent Colors (10x2 grid)
        lay.addWidget(QLabel(tr("lbl_accent"), tab))
        acc_card = QFrame(tab)
        acc_card.setObjectName("Card")
        grid = QGridLayout(acc_card)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setSpacing(10)
        for idx, (_key, name, hx) in enumerate(ACCENT_COLORS):
            btn = QPushButton(acc_card)
            btn.setFixedSize(26, 26)
            btn.setToolTip(f"{name} ({hx})")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, c=hx: self._on_accent_picked(c))
            grid.addWidget(btn, idx // 10, idx % 10)
            self._accent_buttons[hx] = btn
        lay.addWidget(acc_card)

        # Tool Opacity Slider (35% - 100%)
        op_row = QHBoxLayout()
        op_row.addWidget(QLabel(tr("lbl_tool_opacity"), tab))
        op_row.addStretch()
        self._opacity_val = QLabel(f"{self._config.tool_opacity}%", tab)
        self._opacity_val.setObjectName("Badge")
        op_row.addWidget(self._opacity_val)
        lay.addLayout(op_row)

        self._opacity_slider = QSlider(Qt.Orientation.Horizontal, tab)
        self._opacity_slider.setRange(35, 100)
        self._opacity_slider.setValue(int(self._config.tool_opacity))
        self._opacity_slider.valueChanged.connect(lambda v: self._opacity_val.setText(f"{v}%"))
        lay.addWidget(self._opacity_slider)

        lay.addStretch()
        return tab

    def _on_style_changed(self) -> None:
        self._selected_style = str(self._style_combo.currentData())
        self._apply_live_theme()

    def _on_accent_picked(self, hx: str) -> None:
        self._selected_accent = hx
        self._apply_live_theme()

    def _build_features_tab(self) -> QWidget:
        tab = QWidget(self)
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(tab)
        scroll.setWidgetResizable(True)
        inner = QWidget(scroll)
        inner.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 8, 4)
        lay.setSpacing(6)

        self._f_magnifier = self._make_cb(tr("feat_magnifier"), self._config.show_magnifier, inner)
        self._f_snap = self._make_cb(tr("feat_snap"), self._config.smart_window_snap, inner)
        self._f_hint = self._make_cb(tr("feat_hint"), self._config.show_hint_pill, inner)
        self._f_preview = self._make_cb(tr("feat_quick_preview"), self._config.enable_quick_preview, inner)
        self._f_beautify = self._make_cb(tr("feat_beautify"), self._config.enable_beautify, inner)
        self._f_ocr = self._make_cb(tr("feat_ocr"), self._config.enable_ocr, inner)
        self._f_qr = self._make_cb(tr("feat_qr"), self._config.enable_qr, inner)
        self._f_recorder = self._make_cb(tr("feat_recorder"), self._config.enable_recorder, inner)
        self._f_scrolling = self._make_cb(tr("feat_scrolling"), self._config.enable_scrolling, inner)
        self._f_pin = self._make_cb(tr("feat_pin"), self._config.enable_pin, inner)
        self._f_history = self._make_cb(tr("feat_history"), self._config.enable_history, inner)
        self._f_watermark = self._make_cb(tr("feat_watermark"), self._config.enable_watermark, inner)
        self._f_tools = self._make_cb(tr("feat_tools"), self._config.enable_screen_tools, inner)

        for cb in (
            self._f_magnifier,
            self._f_snap,
            self._f_hint,
            self._f_preview,
            self._f_beautify,
            self._f_ocr,
            self._f_qr,
            self._f_recorder,
            self._f_scrolling,
            self._f_pin,
            self._f_history,
            self._f_watermark,
            self._f_tools,
        ):
            lay.addWidget(cb)
        lay.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return tab

    def _build_hotkeys_tab(self) -> QWidget:
        tab = QWidget(self)
        outer = QVBoxLayout(tab)
        outer.setSpacing(10)

        scroll = QScrollArea(tab)
        scroll.setWidgetResizable(True)
        inner = QWidget(scroll)
        inner.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(8)

        self._hk_region, _ = self._make_hotkey_row(inner, tr("hk_region"), self._config.hotkey_region, "region")
        self._hk_full, _ = self._make_hotkey_row(inner, tr("hk_fullscreen"), self._config.hotkey_fullscreen, "fullscreen")
        self._hk_window, _ = self._make_hotkey_row(inner, tr("hk_window"), self._config.hotkey_window, "window")
        self._hk_repeat, _ = self._make_hotkey_row(inner, tr("hk_repeat"), self._config.hotkey_repeat_region, "repeat")
        self._hk_ruler, _ = self._make_hotkey_row(inner, tr("hk_ruler"), self._config.hotkey_ruler, "ruler")
        self._hk_magnifier, _ = self._make_hotkey_row(inner, tr("hk_magnifier"), self._config.hotkey_magnifier, "magnifier")
        self._hk_protractor, _ = self._make_hotkey_row(inner, tr("hk_protractor"), self._config.hotkey_protractor, "protractor")
        self._hk_picker, _ = self._make_hotkey_row(inner, tr("hk_picker"), self._config.hotkey_color_picker, "picker")

        for rec in (
            self._hk_region,
            self._hk_full,
            self._hk_window,
            self._hk_repeat,
            self._hk_ruler,
            self._hk_magnifier,
            self._hk_protractor,
            self._hk_picker,
        ):
            lay.addWidget(rec.parentWidget())
        lay.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        reset_row = QHBoxLayout()
        reset_btn = QPushButton(tr("btn_reset"), tab)
        reset_btn.clicked.connect(self._reset_hotkeys)
        reset_row.addWidget(reset_btn)
        reset_row.addStretch()
        outer.addLayout(reset_row)
        return tab

    def _make_hotkey_row(
        self, parent: QWidget, label_text: str, current_val: str, action_key: str
    ) -> Tuple[HotkeyRecorder, QLabel]:
        card = QFrame(parent)
        card.setObjectName("Card")
        cl = QHBoxLayout(card)
        cl.setContentsMargins(12, 8, 12, 8)
        cl.setSpacing(10)

        left = QVBoxLayout()
        left.setSpacing(2)
        lbl = QLabel(label_text, card)
        ok, msg = self._hotkey_statuses.get(action_key, (True, ""))
        status_lbl = QLabel(f"● {msg}" if msg else "", card)
        status_lbl.setStyleSheet(f"font-size: 11px; color: {'#34D399' if ok else '#FBBF24'};")
        left.addWidget(lbl)
        left.addWidget(status_lbl)
        cl.addLayout(left, 1)

        rec = HotkeyRecorder(current_val, card)
        rec.setFixedWidth(175)
        rec.hotkey_changed.connect(
            lambda val, s=status_lbl: (
                s.setText("● OK" if val else "● —"),
                s.setStyleSheet("font-size: 11px; color: #38BDF8;"),
            )
        )
        cl.addWidget(rec)

        clear_btn = QPushButton("✕", card)
        clear_btn.setFixedSize(28, 28)
        clear_btn.clicked.connect(lambda: rec.set_hotkey(""))
        cl.addWidget(clear_btn)
        return rec, status_lbl

    def _reset_hotkeys(self) -> None:
        self._hk_region.set_hotkey("PrintScreen")
        self._hk_full.set_hotkey("Ctrl+Shift+PrintScreen")
        self._hk_window.set_hotkey("Alt+PrintScreen")
        self._hk_repeat.set_hotkey("Ctrl+Shift+R")
        self._hk_ruler.set_hotkey("Ctrl+Alt+R")
        self._hk_magnifier.set_hotkey("Ctrl+Alt+M")
        self._hk_protractor.set_hotkey("Ctrl+Alt+G")
        self._hk_picker.set_hotkey("Ctrl+Alt+C")

    def _build_saving_tab(self) -> QWidget:
        tab = QWidget(self)
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(tab)
        scroll.setWidgetResizable(True)
        inner = QWidget(scroll)
        inner.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 8, 4)
        lay.setSpacing(10)

        lay.addWidget(QLabel(tr("lbl_save_dir"), inner))
        dir_row = QHBoxLayout()
        self._save_dir_edit = QLineEdit(self._config.save_dir or get_default_save_dir(), inner)
        browse_btn = QPushButton(tr("btn_browse"), inner)
        browse_btn.clicked.connect(self._browse_folder)
        dir_row.addWidget(self._save_dir_edit, 1)
        dir_row.addWidget(browse_btn)
        lay.addLayout(dir_row)

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(12)
        fmt_col = QVBoxLayout()
        fmt_col.addWidget(QLabel(tr("lbl_format"), inner))
        self._format_combo = QComboBox(inner)
        self._format_combo.addItems(["PNG", "JPEG", "WEBP"])
        self._format_combo.setCurrentText(self._config.image_format.upper())
        fmt_col.addWidget(self._format_combo)

        pref_col = QVBoxLayout()
        pref_col.addWidget(QLabel(tr("lbl_prefix"), inner))
        self._prefix_edit = QLineEdit(self._config.filename_prefix, inner)
        pref_col.addWidget(self._prefix_edit)
        fmt_row.addLayout(fmt_col, 1)
        fmt_row.addLayout(pref_col, 2)
        lay.addLayout(fmt_row)

        # Screen recording format & FPS
        rec_row = QHBoxLayout()
        rec_row.setSpacing(12)
        rec_fmt_col = QVBoxLayout()
        rec_fmt_col.addWidget(QLabel(tr("lbl_rec_format"), inner))
        self._rec_format_combo = QComboBox(inner)
        import shutil as _shutil

        rec_items = [
            ("mp4", "MP4 (H.264)"),
            ("gif", "GIF (Анимация)"),
            ("webp", "WebP (Анимация)"),
            ("apng", "APNG (Без потерь)"),
            ("avi", "AVI (Motion-JPEG)"),
        ]
        if _shutil.which("ffmpeg"):
            rec_items.extend([("webm", "WebM (VP9)"), ("mkv", "MKV (H.264)")])
        for key, label in rec_items:
            self._rec_format_combo.addItem(label, key)
        ridx = self._rec_format_combo.findData((self._config.record_format or "mp4").lower())
        if ridx >= 0:
            self._rec_format_combo.setCurrentIndex(ridx)
        rec_fmt_col.addWidget(self._rec_format_combo)

        rec_fps_col = QVBoxLayout()
        rec_fps_col.addWidget(QLabel(tr("lbl_rec_fps"), inner))
        self._rec_fps_combo = QComboBox(inner)
        for fps_val in (10, 12, 15, 20, 24, 30):
            self._rec_fps_combo.addItem(f"{fps_val} FPS", fps_val)
        fidx = self._rec_fps_combo.findData(int(self._config.record_fps))
        if fidx >= 0:
            self._rec_fps_combo.setCurrentIndex(fidx)
        else:
            self._rec_fps_combo.setCurrentIndex(2)  # 15 FPS
        rec_fps_col.addWidget(self._rec_fps_combo)

        rec_row.addLayout(rec_fmt_col, 2)
        rec_row.addLayout(rec_fps_col, 1)
        lay.addLayout(rec_row)

        q_row = QHBoxLayout()
        q_row.addWidget(QLabel(tr("lbl_quality"), inner))
        q_row.addStretch()
        self._quality_val = QLabel(f"{self._config.jpeg_quality}%", inner)
        q_row.addWidget(self._quality_val)
        lay.addLayout(q_row)

        self._quality_slider = QSlider(Qt.Orientation.Horizontal, inner)
        self._quality_slider.setRange(50, 100)
        self._quality_slider.setValue(int(self._config.jpeg_quality))
        self._quality_slider.valueChanged.connect(lambda v: self._quality_val.setText(f"{v}%"))
        lay.addWidget(self._quality_slider)

        self._copy_qsave_cb = self._make_cb(tr("cb_copy_qsave"), self._config.copy_on_quick_save, inner)
        lay.addWidget(self._copy_qsave_cb)

        self._copy_file_cb = self._make_cb(tr("cb_copy_file"), self._config.copy_as_file_on_quick_save, inner)
        lay.addWidget(self._copy_file_cb)

        # Watermark section
        wm_card = QFrame(inner)
        wm_card.setObjectName("Card")
        wml = QVBoxLayout(wm_card)
        wml.setContentsMargins(10, 10, 10, 10)
        wml.setSpacing(8)
        wm_row = QHBoxLayout()
        wm_row.addWidget(QLabel(tr("lbl_watermark_text"), wm_card))
        self._wm_text_edit = QLineEdit(self._config.watermark_text, wm_card)
        wm_row.addWidget(self._wm_text_edit, 1)
        self._wm_pos_combo = QComboBox(wm_card)
        for pos_key, pos_lbl in (
            ("bottom-right", "↘"),
            ("bottom-left", "↙"),
            ("top-right", "↗"),
            ("top-left", "↖"),
            ("center", "◎"),
        ):
            self._wm_pos_combo.addItem(pos_lbl, pos_key)
        pidx = self._wm_pos_combo.findData(self._config.watermark_position)
        if pidx >= 0:
            self._wm_pos_combo.setCurrentIndex(pidx)
        wm_row.addWidget(self._wm_pos_combo)
        wml.addLayout(wm_row)

        wmo_row = QHBoxLayout()
        wmo_row.addWidget(QLabel(tr("lbl_watermark_opacity"), wm_card))
        self._wm_op_slider = QSlider(Qt.Orientation.Horizontal, wm_card)
        self._wm_op_slider.setRange(10, 100)
        self._wm_op_slider.setValue(int(self._config.watermark_opacity))
        self._wm_op_val = QLabel(f"{self._config.watermark_opacity}%", wm_card)
        self._wm_op_slider.valueChanged.connect(lambda v: self._wm_op_val.setText(f"{v}%"))
        wmo_row.addWidget(self._wm_op_slider, 1)
        wmo_row.addWidget(self._wm_op_val)
        wml.addLayout(wmo_row)
        lay.addWidget(wm_card)

        lay.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return tab

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, tr("lbl_save_dir"), self._save_dir_edit.text()
        )
        if folder:
            self._save_dir_edit.setText(folder)

    def _apply_and_close(self) -> None:
        self._config.language = str(self._lang_combo.currentData())
        self._config.ui_style = self._selected_style
        self._config.accent_color = self._selected_accent
        self._config.tool_opacity = int(self._opacity_slider.value())

        self._config.autostart = self._autostart_cb.isChecked()
        self._config.show_notifications = self._notify_cb.isChecked()
        self._config.tray_click_action = str(self._tray_action_combo.currentData())

        self._config.show_magnifier = self._f_magnifier.isChecked()
        self._config.smart_window_snap = self._f_snap.isChecked()
        self._config.show_hint_pill = self._f_hint.isChecked()
        self._config.enable_quick_preview = self._f_preview.isChecked()
        self._config.enable_beautify = self._f_beautify.isChecked()
        self._config.enable_ocr = self._f_ocr.isChecked()
        self._config.enable_qr = self._f_qr.isChecked()
        self._config.enable_recorder = self._f_recorder.isChecked()
        self._config.enable_scrolling = self._f_scrolling.isChecked()
        self._config.enable_pin = self._f_pin.isChecked()
        self._config.enable_history = self._f_history.isChecked()
        self._config.enable_watermark = self._f_watermark.isChecked()
        self._config.enable_screen_tools = self._f_tools.isChecked()

        self._config.hotkey_region = self._hk_region.hotkey()
        self._config.hotkey_fullscreen = self._hk_full.hotkey()
        self._config.hotkey_window = self._hk_window.hotkey()
        self._config.hotkey_repeat_region = self._hk_repeat.hotkey()
        self._config.hotkey_ruler = self._hk_ruler.hotkey()
        self._config.hotkey_magnifier = self._hk_magnifier.hotkey()
        self._config.hotkey_protractor = self._hk_protractor.hotkey()
        self._config.hotkey_color_picker = self._hk_picker.hotkey()

        self._config.save_dir = self._save_dir_edit.text().strip() or get_default_save_dir()
        self._config.image_format = self._format_combo.currentText()
        self._config.filename_prefix = self._prefix_edit.text().strip() or "LumenShot"
        self._config.record_format = str(self._rec_format_combo.currentData() or "mp4")
        self._config.record_fps = int(self._rec_fps_combo.currentData() or 15)
        self._config.jpeg_quality = int(self._quality_slider.value())
        self._config.copy_on_quick_save = self._copy_qsave_cb.isChecked()
        self._config.copy_as_file_on_quick_save = self._copy_file_cb.isChecked()

        self._config.watermark_text = self._wm_text_edit.text().strip() or "LumenShot"
        self._config.watermark_position = str(self._wm_pos_combo.currentData())
        self._config.watermark_opacity = int(self._wm_op_slider.value())

        self._config.save()
        self.settings_applied.emit()
        self.accept()
