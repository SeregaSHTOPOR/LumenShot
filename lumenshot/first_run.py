"""Lazy-loaded First-Run Personalization Wizard (Language, 5 Styles + Live Preview, 20 Accents, Video Guide choice)."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, APP_VERSION
from .config import AppConfig
from .i18n import LANGUAGES, set_language, tr
from .icons import _draw_gear, create_app_icon, create_app_pixmap, make_tool_icon
from .theme import (
    ACCENT_COLORS,
    STYLE_KEYS,
    build_dialog_qss,
    build_toolbar_qss,
    get_theme_tokens,
)


class _StyleShowcaseWidget(QWidget):
    """Live miniature preview of the themed Ruler, Protractor & Magnifier."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._style = "modern"
        self._accent = "#6366F1"
        self.setFixedHeight(78)

    def set_theme(self, style: str, accent: str) -> None:
        self._style = style
        self._accent = accent
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        st = self._style
        acc = QColor(self._accent)
        w, h = float(self.width()), float(self.height())

        # 1. Mini Ruler
        rr = QRectF(4, 18, 210, 38)
        if st == "skeuo":
            wg = QLinearGradient(rr.topLeft(), rr.bottomLeft())
            wg.setColorAt(0.0, QColor("#EBC48A"))
            wg.setColorAt(1.0, QColor("#A66F30"))
            p.setPen(QPen(QColor("#5C3712"), 1.6))
            p.setBrush(QBrush(wg))
            p.drawRoundedRect(rr, 3, 3)
            tcol = QColor("#2D1808")
        elif st == "glass":
            gg = QLinearGradient(rr.topLeft(), rr.bottomLeft())
            gg.setColorAt(0.0, QColor(255, 255, 255, 110))
            gg.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 82))
            p.setPen(QPen(QColor(255, 255, 255, 205), 1.4))
            p.setBrush(QBrush(gg))
            p.drawRoundedRect(rr, 12, 12)
            tcol = QColor("#FFFFFF")
        elif st == "cyberpunk":
            path = QPainterPath()
            path.moveTo(rr.left() + 10, rr.top())
            path.lineTo(rr.right() - 10, rr.top())
            path.lineTo(rr.right(), rr.top() + 10)
            path.lineTo(rr.right(), rr.bottom() - 10)
            path.lineTo(rr.right() - 10, rr.bottom())
            path.lineTo(rr.left() + 10, rr.bottom())
            path.lineTo(rr.left(), rr.bottom() - 10)
            path.lineTo(rr.left(), rr.top() + 10)
            path.closeSubpath()
            p.setPen(QPen(acc, 1.6))
            p.setBrush(QColor("#060814"))
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCEE0A"))
            p.drawRect(QRectF(rr.left() + 12, rr.top() + 1, 32, 3))
            tcol = QColor("#FCEE0A")
        elif st == "steampunk":
            bg = QLinearGradient(rr.topLeft(), rr.bottomLeft())
            bg.setColorAt(0.0, QColor("#E2B362"))
            bg.setColorAt(0.5, QColor("#7A4918"))
            bg.setColorAt(1.0, QColor("#3A210B"))
            p.setPen(QPen(QColor("#FCE3A6"), 1.6))
            p.setBrush(QBrush(bg))
            p.drawRoundedRect(rr, 4, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCE3A6"))
            for rx in (rr.left() + 7, rr.right() - 7):
                p.drawEllipse(QPointF(rx, rr.center().y()), 2.2, 2.2)
            tcol = QColor("#FCE3A6")
        else:
            p.setPen(QPen(acc, 1.4))
            p.setBrush(QColor(18, 22, 34, 225))
            p.drawRoundedRect(rr, 7, 7)
            tcol = QColor("#E2E8F0")

        p.setPen(QPen(tcol, 1.0))
        for tx in range(18, 196, 8):
            th = 11 if tx % 40 == 0 else 6
            p.drawLine(QPointF(rr.left() + tx, rr.top() + 1), QPointF(rr.left() + tx, rr.top() + th))
        p.setFont(QFont("Georgia" if st == "steampunk" else "Consolas", 8, QFont.Weight.Bold))
        p.setPen(tcol)
        p.drawText(QRectF(rr.left(), rr.top() + 17, rr.width(), 18), Qt.AlignmentFlag.AlignCenter, "210 px")

        # 2. Mini Protractor
        pc = QPointF(w * 0.56, h * 0.50)
        pr = 29.0
        if st == "skeuo":
            cg = QConicalGradient(pc, 30)
            cg.setColorAt(0.0, QColor("#E2E8F0"))
            cg.setColorAt(0.5, QColor("#64748B"))
            cg.setColorAt(1.0, QColor("#E2E8F0"))
            p.setPen(QPen(QColor("#334155"), 1.8))
            p.setBrush(QBrush(cg))
            p.drawEllipse(pc, pr, pr)
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 215), 1.6))
            p.setBrush(QColor(255, 255, 255, 45))
            p.drawEllipse(pc, pr, pr)
        elif st == "cyberpunk":
            p.setPen(QPen(acc, 1.6))
            p.setBrush(QColor("#060814"))
            p.drawEllipse(pc, pr, pr)
        elif st == "steampunk":
            p.setPen(QPen(QColor("#FCE3A6"), 2.0))
            p.setBrush(QColor("#4A2B11"))
            p.drawEllipse(pc, pr, pr)
            p.setBrush(QColor("#C6832B"))
            _draw_gear(p, pc, 11.0, 8.0, 8)
        else:
            p.setPen(QPen(acc, 1.5))
            p.setBrush(QColor(18, 22, 34, 200))
            p.drawEllipse(pc, pr, pr)
        p.setPen(QPen(QColor("#00F0FF") if st == "cyberpunk" else QColor("#38BDF8"), 1.6))
        p.drawLine(pc, pc + QPointF(pr - 2, 0))
        p.setPen(QPen(QColor("#FF0055") if st == "cyberpunk" else QColor("#F43F5E"), 1.6))
        p.drawLine(pc, pc + QPointF(18, -18))

        # 3. Mini Magnifier
        mc = QPointF(w * 0.82, h * 0.44)
        mr = 23.0
        p.save()
        p.translate(mc)
        p.rotate(45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(
            QColor("#5C2B10") if st == "skeuo" else (
                QColor(255, 255, 255, 110) if st == "glass" else (
                    QColor("#070914") if st == "cyberpunk" else (
                        QColor("#7A4918") if st == "steampunk" else QColor("#334155")
                    )
                )
            )
        )
        p.drawRoundedRect(QRectF(mr - 2, -4.5, 25, 9), 4, 4)
        p.restore()

        if st == "steampunk":
            p.setPen(QPen(QColor("#3B1F06"), 1.0))
            p.setBrush(QColor("#C6832B"))
            _draw_gear(p, mc, mr + 5.5, mr + 1.5, 12)
            p.setPen(QPen(QColor("#FCE3A6"), 2.5))
            p.setBrush(QColor("#1A120C"))
            p.drawEllipse(mc, mr, mr)
        elif st == "cyberpunk":
            octp = QPainterPath()
            for i in range(8):
                a = math.radians(i * 45 + 22.5)
                pt = QPointF(mc.x() + math.cos(a) * mr, mc.y() + math.sin(a) * mr)
                octp.moveTo(pt) if i == 0 else octp.lineTo(pt)
            octp.closeSubpath()
            p.setPen(QPen(acc, 2.2))
            p.setBrush(QColor("#070A16"))
            p.drawPath(octp)
        elif st == "skeuo":
            p.setPen(QPen(QColor("#E2E8F0"), 3.2))
            p.setBrush(QColor("#141E30"))
            p.drawEllipse(mc, mr, mr)
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 225), 2.8))
            p.setBrush(QColor(255, 255, 255, 42))
            p.drawEllipse(mc, mr, mr)
        else:
            p.setPen(QPen(acc, 2.6))
            p.setBrush(QColor("#141C2E"))
            p.drawEllipse(mc, mr, mr)

        p.setPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#FCE3A6") if st == "steampunk" else QColor("#FFFFFF")))
        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        p.drawText(QRectF(mc.x() - 16, mc.y() - 8, 32, 16), Qt.AlignmentFlag.AlignCenter, "8×")
        p.end()


class FirstRunWizard(QDialog):
    """Welcome & Personalization wizard shown once after installation (Language, Style, Accent, Video Guide)."""

    completed = Signal(bool)  # True = open video tutorial

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._lang = config.language
        self._style = config.ui_style
        self._accent = config.accent_color
        self._accent_buttons: Dict[str, QPushButton] = {}
        self._mini_icon_btns: List[Tuple[str, QPushButton]] = []

        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(670, 560)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(13)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        self._logo = QLabel(self)
        hdr.addWidget(self._logo)
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        self._title_lbl = QLabel("", self)
        self._title_lbl.setObjectName("Title")
        self._sub_lbl = QLabel("", self)
        self._sub_lbl.setObjectName("Muted")
        tcol.addWidget(self._title_lbl)
        tcol.addWidget(self._sub_lbl)
        hdr.addLayout(tcol)
        hdr.addStretch()
        badge = QLabel(f"v{APP_VERSION}", self)
        badge.setObjectName("Badge")
        hdr.addWidget(badge)
        root.addLayout(hdr)

        # Language & Style selectors
        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        lcol = QVBoxLayout()
        self._lbl_lang = QLabel("", self)
        self._lang_combo = QComboBox(self)
        for code, native in LANGUAGES:
            self._lang_combo.addItem(native, code)
        idx = self._lang_combo.findData(self._lang)
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        lcol.addWidget(self._lbl_lang)
        lcol.addWidget(self._lang_combo)

        scol = QVBoxLayout()
        self._lbl_style = QLabel("", self)
        self._style_combo = QComboBox(self)
        for sk in STYLE_KEYS:
            self._style_combo.addItem(sk, sk)
        sidx = self._style_combo.findData(self._style)
        if sidx >= 0:
            self._style_combo.setCurrentIndex(sidx)
        self._style_combo.currentIndexChanged.connect(self._on_style_changed)
        scol.addWidget(self._lbl_style)
        scol.addWidget(self._style_combo)

        top_row.addLayout(lcol, 1)
        top_row.addLayout(scol, 1)
        root.addLayout(top_row)

        # Live Preview Card (toolbar + themed instruments)
        preview_card = QFrame(self)
        preview_card.setObjectName("Card")
        pl = QVBoxLayout(preview_card)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(8)

        phdr = QHBoxLayout()
        self._preview_title = QLabel("", preview_card)
        self._preview_title.setStyleSheet("font-weight: 700;")
        pbadge = QLabel("1920 × 1080 px", preview_card)
        pbadge.setObjectName("Badge")
        phdr.addWidget(self._preview_title)
        phdr.addStretch()
        phdr.addWidget(pbadge)
        pl.addLayout(phdr)

        self._mini_bar = QFrame(preview_card)
        self._mini_bar.setObjectName("FloatingBar")
        mbl = QHBoxLayout(self._mini_bar)
        mbl.setContentsMargins(8, 6, 8, 6)
        mbl.setSpacing(6)
        self._mini_copy_btn = QPushButton("Copy", self._mini_bar)
        self._mini_copy_btn.setObjectName("PrimaryAction")
        self._mini_copy_btn.setFixedHeight(30)
        mbl.addWidget(self._mini_copy_btn)
        for icon_name in ("pen", "arrow", "step", "ocr", "qr", "beautify", "pin"):
            b = QPushButton(self._mini_bar)
            b.setFixedSize(32, 30)
            b.setIconSize(QSize(18, 18))
            mbl.addWidget(b)
            self._mini_icon_btns.append((icon_name, b))
        mbl.addStretch()
        pl.addWidget(self._mini_bar)

        self._showcase = _StyleShowcaseWidget(preview_card)
        pl.addWidget(self._showcase)
        root.addWidget(preview_card)

        # 20 Accent Colors
        self._lbl_accent = QLabel("", self)
        root.addWidget(self._lbl_accent)
        acc_box = QFrame(self)
        acc_box.setObjectName("Card")
        grid = QGridLayout(acc_box)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setSpacing(8)
        for i, (_k, name, hx) in enumerate(ACCENT_COLORS):
            btn = QPushButton(acc_box)
            btn.setFixedSize(24, 24)
            btn.setToolTip(f"{name} ({hx})")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, c=hx: self._on_accent_picked(c))
            grid.addWidget(btn, i // 10, i % 10)
            self._accent_buttons[hx] = btn
        root.addWidget(acc_box)

        # Footer buttons: Skip tutorial OR Watch video tutorial
        foot = QHBoxLayout()
        foot.addStretch()
        self._btn_skip = QPushButton("", self)
        self._btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_skip.clicked.connect(lambda: self._finish(show_tutorial=False))
        self._btn_tutorial = QPushButton("", self)
        self._btn_tutorial.setObjectName("Primary")
        self._btn_tutorial.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_tutorial.clicked.connect(lambda: self._finish(show_tutorial=True))
        foot.addWidget(self._btn_skip)
        foot.addWidget(self._btn_tutorial)
        root.addLayout(foot)

        self._refresh_texts()
        self._apply_live_theme()

    def _on_lang_changed(self) -> None:
        self._lang = str(self._lang_combo.currentData())
        set_language(self._lang)
        self._refresh_texts()

    def _on_style_changed(self) -> None:
        self._style = str(self._style_combo.currentData())
        self._apply_live_theme()

    def _on_accent_picked(self, hx: str) -> None:
        self._accent = hx
        self._apply_live_theme()

    def _refresh_texts(self) -> None:
        is_ru = self._lang == "ru"
        self.setWindowTitle(f"Добро пожаловать в {APP_NAME}" if is_ru else f"Welcome to {APP_NAME}")
        self._title_lbl.setText(f"Настройка {APP_NAME}" if is_ru else f"Customize {APP_NAME}")
        self._sub_lbl.setText(tr("inst_welcome"))
        self._lbl_lang.setText(tr("lbl_language"))
        self._lbl_style.setText(tr("lbl_style"))
        for i, sk in enumerate(STYLE_KEYS):
            self._style_combo.setItemText(i, tr(f"style_{sk}"))
        self._preview_title.setText(tr("inst_preview"))
        self._mini_copy_btn.setText(tr("ov_copy").strip())
        self._lbl_accent.setText(tr("lbl_accent"))
        self._btn_skip.setText("Пропустить обучение" if is_ru else "Skip Tutorial")
        self._btn_tutorial.setText("Посмотреть видео-инструкцию →" if is_ru else "Watch Video Guide →")

    def _apply_live_theme(self) -> None:
        tokens = get_theme_tokens(self._style, self._accent, 92)
        self.setStyleSheet(build_dialog_qss(tokens))
        self.setWindowIcon(create_app_icon(self._style, self._accent))
        self._logo.setPixmap(create_app_pixmap(42, style=self._style, accent=self._accent))
        self._mini_bar.setStyleSheet(build_toolbar_qss(tokens))
        self._mini_copy_btn.setIcon(make_tool_icon("copy", "#FFFFFF", style=self._style, accent=self._accent))
        for name, btn in self._mini_icon_btns:
            btn.setIcon(make_tool_icon(name, style=self._style, accent=self._accent))
        self._showcase.set_theme(self._style, self._accent)
        for hx, btn in self._accent_buttons.items():
            sel = hx.upper() == self._accent.upper()
            border = "2.5px solid #FFFFFF" if sel else "1.5px solid rgba(255,255,255,0.28)"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border-radius: 12px; border: {border}; padding: 0; }}"
                f"QPushButton:hover {{ border: 2.5px solid #FFFFFF; }}"
            )

    def _finish(self, show_tutorial: bool) -> None:
        self._config.language = self._lang
        self._config.ui_style = self._style
        self._config.accent_color = self._accent
        self._config.save()
        set_language(self._lang)
        self.completed.emit(show_tutorial)
        self.accept()
