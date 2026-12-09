"""Single-file interactive Windows Setup Wizard for LumenShot.

During installation the user configures:
- Language (20 languages, live-updating wizard)
- Visual Style (5 styles) + Accent Color (20 colors) with a LIVE interactive preview
- Windows Autostart + Desktop & Start Menu shortcuts + Install folder
- Option at the end to Launch & View Tutorial or Skip Tutorial
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from lumenshot import APP_NAME, APP_VERSION
from lumenshot.autostart import APP_REG_NAME, RUN_KEY_PATH
from lumenshot.config import AppConfig
from lumenshot.hotkeys import disable_windows_snipping_printscreen
from lumenshot.i18n import LANGUAGES, set_language, tr
from lumenshot.icons import _draw_gear, create_app_icon, create_app_pixmap, make_tool_icon
from lumenshot.settings_dialog import ModernCheckBox
from lumenshot.theme import (
    ACCENT_COLORS,
    STYLE_KEYS,
    build_dialog_qss,
    build_toolbar_qss,
    get_theme_tokens,
)
from lumenshot.uninstaller import UNINSTALL_KEY_PATH


def _get_payload_exe() -> Path:
    """Locate bundled LumenShot.exe inside PyInstaller _MEIPASS or local dist/."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = Path(sys._MEIPASS) / "payload" / "LumenShot.exe"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "dist" / "LumenShot.exe"


def _default_install_dir() -> str:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return str(Path(local) / "Programs" / APP_NAME)


def _create_shortcut(target_exe: Path, lnk_path: Path, description: str) -> None:
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    ps = (
        f"$s = (New-Object -COM WScript.Shell).CreateShortcut('{str(lnk_path)}');"
        f"$s.TargetPath = '{str(target_exe)}';"
        f"$s.WorkingDirectory = '{str(target_exe.parent)}';"
        f"$s.Description = '{description}';"
        f"$s.Save()"
    )
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
        capture_output=True,
        timeout=15,
        creationflags=creationflags,
    )


def _set_installed_autostart(exe_path: Path, enabled: bool) -> None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_READ,
        ) as key:
            if enabled:
                winreg.SetValueEx(key, APP_REG_NAME, 0, winreg.REG_SZ, f'"{exe_path}" --minimized')
            else:
                try:
                    winreg.DeleteValue(key, APP_REG_NAME)
                except FileNotFoundError:
                    pass
    except OSError:
        pass


def _register_windows_uninstall(target_exe: Path) -> None:
    """Register LumenShot in Windows Settings -> Apps -> Installed Apps."""
    try:
        size_kb = max(1024, int(target_exe.stat().st_size // 1024))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY_PATH) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
            winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, f'"{target_exe}",0')
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(target_exe.parent))
            winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{target_exe}" --uninstall')
            winreg.SetValueEx(key, "QuietUninstallString", 0, winreg.REG_SZ, f'"{target_exe}" --uninstall --quiet')
            winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    except OSError:
        pass


class _StyleShowcaseWidget(QWidget):
    """Live miniature preview of the themed Ruler, Magnifier, and Protractor inside the Installer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._style = "modern"
        self._accent = "#6366F1"
        self.setFixedHeight(74)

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

        # 1. Mini Themed Ruler (left)
        rr = QRectF(4, 16, 200, 38)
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
            gg.setColorAt(0.0, QColor(255, 255, 255, 105))
            gg.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 80))
            p.setPen(QPen(QColor(255, 255, 255, 200), 1.4))
            p.setBrush(QBrush(gg))
            p.drawRoundedRect(rr, 11, 11)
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
            p.drawRect(QRectF(rr.left() + 12, rr.top() + 1, 30, 3))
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
            p.setBrush(QColor(18, 22, 34, 220))
            p.drawRoundedRect(rr, 7, 7)
            tcol = QColor("#E2E8F0")

        p.setPen(QPen(tcol, 1.0))
        for tx in range(18, 186, 8):
            th = 11 if tx % 40 == 0 else 6
            p.drawLine(QPointF(rr.left() + tx, rr.top() + 1), QPointF(rr.left() + tx, rr.top() + th))
        p.setFont(QFont("Georgia" if st == "steampunk" else "Consolas", 8, QFont.Weight.Bold))
        p.setPen(tcol)
        p.drawText(QRectF(rr.left(), rr.top() + 17, rr.width(), 18), Qt.AlignmentFlag.AlignCenter, "200 px")

        # 2. Mini Themed Protractor (center)
        pc = QPointF(w * 0.54, h * 0.52)
        pr = 28.0
        if st == "skeuo":
            cg = QConicalGradient(pc, 30)
            cg.setColorAt(0.0, QColor("#E2E8F0"))
            cg.setColorAt(0.5, QColor("#64748B"))
            cg.setColorAt(1.0, QColor("#E2E8F0"))
            p.setPen(QPen(QColor("#334155"), 1.8))
            p.setBrush(QBrush(cg))
            p.drawEllipse(pc, pr, pr)
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 210), 1.6))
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

        # 3. Mini Themed Magnifier (right)
        mc = QPointF(w * 0.80, h * 0.44)
        mr = 22.0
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
        p.drawRoundedRect(QRectF(mr - 2, -4.5, 24, 9), 4, 4)
        p.restore()

        if st == "steampunk":
            p.setPen(QPen(QColor("#3B1F06"), 1.0))
            p.setBrush(QColor("#C6832B"))
            _draw_gear(p, mc, mr + 5.0, mr + 1.5, 12)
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


class SetupWizard(QDialog):
    def __init__(self) -> None:
        super().__init__(None)
        self._lang = "ru"
        self._style = "modern"
        self._accent = "#6366F1"
        self._installed_exe: Path | None = None
        self._accent_buttons: dict[str, QPushButton] = {}
        self._checkboxes: list[ModernCheckBox] = []

        set_language(self._lang)
        self.setWindowIcon(create_app_icon())
        self.setFixedSize(700, 650)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        self._logo = QLabel(self)
        self._logo.setPixmap(create_app_pixmap(42, style=self._style, accent=self._accent))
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

        # Pages: 0 = Configure & Live Preview, 1 = Finished (Tutorial choice)
        self._stack = QStackedWidget(self)
        self._stack.addWidget(self._build_config_page())
        self._stack.addWidget(self._build_finish_page())
        root.addWidget(self._stack, 1)

        self._refresh_texts()
        self._apply_live_theme()

    def _build_config_page(self) -> QWidget:
        page = QWidget(self)
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # Row 1: Language + Style selectors
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        lcol = QVBoxLayout()
        self._lbl_lang = QLabel("", page)
        self._lang_combo = QComboBox(page)
        for code, native in LANGUAGES:
            self._lang_combo.addItem(native, code)
        self._lang_combo.setCurrentIndex(0)
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        lcol.addWidget(self._lbl_lang)
        lcol.addWidget(self._lang_combo)

        scol = QVBoxLayout()
        self._lbl_style = QLabel("", page)
        self._style_combo = QComboBox(page)
        for sk in STYLE_KEYS:
            self._style_combo.addItem(sk, sk)
        self._style_combo.currentIndexChanged.connect(self._on_style_changed)
        scol.addWidget(self._lbl_style)
        scol.addWidget(self._style_combo)

        top_row.addLayout(lcol, 1)
        top_row.addLayout(scol, 1)
        lay.addLayout(top_row)

        # Row 2: Live Style Preview Card
        self._preview_card = QFrame(page)
        self._preview_card.setObjectName("Card")
        pl = QVBoxLayout(self._preview_card)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(8)

        phdr = QHBoxLayout()
        self._preview_title = QLabel("", self._preview_card)
        self._preview_title.setStyleSheet("font-weight: 700;")
        self._preview_badge = QLabel("1920 × 1080 px", self._preview_card)
        self._preview_badge.setObjectName("Badge")
        phdr.addWidget(self._preview_title)
        phdr.addStretch()
        phdr.addWidget(self._preview_badge)
        pl.addLayout(phdr)

        # Mini floating toolbar preview inside card (uses real style-transformed icons!)
        self._mini_bar = QFrame(self._preview_card)
        self._mini_bar.setObjectName("FloatingBar")
        mbl = QHBoxLayout(self._mini_bar)
        mbl.setContentsMargins(8, 6, 8, 6)
        mbl.setSpacing(6)
        self._mini_copy_btn = QPushButton("Copy", self._mini_bar)
        self._mini_copy_btn.setObjectName("PrimaryAction")
        self._mini_copy_btn.setFixedHeight(30)
        mbl.addWidget(self._mini_copy_btn)
        self._mini_icon_btns: list[tuple[str, QPushButton]] = []
        for icon_name in ("pen", "arrow", "step", "ocr", "qr", "beautify", "pin"):
            b = QPushButton(self._mini_bar)
            b.setFixedSize(32, 30)
            b.setIconSize(QSize(18, 18))
            mbl.addWidget(b)
            self._mini_icon_btns.append((icon_name, b))
        mbl.addStretch()
        pl.addWidget(self._mini_bar)

        # Mini live showcase of the themed Ruler, Protractor & Magnifier!
        self._instrument_showcase = _StyleShowcaseWidget(self._preview_card)
        pl.addWidget(self._instrument_showcase)
        lay.addWidget(self._preview_card)

        # Row 3: 20 Accent Color Swatches
        self._lbl_accent = QLabel("", page)
        lay.addWidget(self._lbl_accent)
        acc_box = QFrame(page)
        acc_box.setObjectName("Card")
        grid = QGridLayout(acc_box)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setSpacing(8)
        for idx, (_k, name, hx) in enumerate(ACCENT_COLORS):
            btn = QPushButton(acc_box)
            btn.setFixedSize(24, 24)
            btn.setToolTip(f"{name} ({hx})")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, c=hx: self._on_accent_picked(c))
            grid.addWidget(btn, idx // 10, idx % 10)
            self._accent_buttons[hx] = btn
        lay.addWidget(acc_box)

        # Row 4: Install folder + Autostart + Desktop Shortcut
        self._lbl_dir = QLabel("", page)
        lay.addWidget(self._lbl_dir)
        drow = QHBoxLayout()
        self._dir_edit = QLineEdit(_default_install_dir(), page)
        self._browse_btn = QPushButton("", page)
        self._browse_btn.clicked.connect(self._browse_dir)
        drow.addWidget(self._dir_edit, 1)
        drow.addWidget(self._browse_btn)
        lay.addLayout(drow)

        opts_row = QHBoxLayout()
        self._autostart_cb = ModernCheckBox("", self._accent, page)
        self._autostart_cb.setChecked(True)
        self._desktop_cb = ModernCheckBox("", self._accent, page)
        self._desktop_cb.setChecked(True)
        self._checkboxes.extend([self._autostart_cb, self._desktop_cb])
        opts_row.addWidget(self._autostart_cb, 1)
        opts_row.addWidget(self._desktop_cb, 1)
        lay.addLayout(opts_row)

        # Install footer
        foot = QHBoxLayout()
        foot.addStretch()
        self._cancel_btn = QPushButton("", page)
        self._cancel_btn.clicked.connect(self.reject)
        self._install_btn = QPushButton("", page)
        self._install_btn.setObjectName("Primary")
        self._install_btn.clicked.connect(self._run_install)
        foot.addWidget(self._cancel_btn)
        foot.addWidget(self._install_btn)
        lay.addLayout(foot)
        return page

    def _build_finish_page(self) -> QWidget:
        page = QWidget(self)
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 24, 10, 12)
        lay.setSpacing(16)

        card = QFrame(page)
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 22, 22, 22)
        cl.setSpacing(12)

        self._done_title = QLabel("", card)
        self._done_title.setObjectName("Title")
        self._done_path = QLabel("", card)
        self._done_path.setObjectName("Muted")
        self._done_path.setWordWrap(True)
        self._done_hint = QLabel("", card)
        self._done_hint.setWordWrap(True)

        cl.addWidget(self._done_title)
        cl.addWidget(self._done_path)
        cl.addWidget(self._done_hint)
        lay.addWidget(card)
        lay.addStretch()

        # Choice: Launch with Tutorial OR Skip Tutorial & Launch OR Close
        row = QHBoxLayout()
        row.setSpacing(10)
        self._btn_skip_launch = QPushButton("", page)
        self._btn_skip_launch.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_skip_launch.clicked.connect(lambda: self._launch_and_close(with_tutorial=False))

        self._btn_tutorial_launch = QPushButton("", page)
        self._btn_tutorial_launch.setObjectName("Primary")
        self._btn_tutorial_launch.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_tutorial_launch.clicked.connect(lambda: self._launch_and_close(with_tutorial=True))

        self._btn_close_only = QPushButton("", page)
        self._btn_close_only.clicked.connect(self.accept)

        row.addWidget(self._btn_close_only)
        row.addStretch()
        row.addWidget(self._btn_skip_launch)
        row.addWidget(self._btn_tutorial_launch)
        lay.addLayout(row)
        return page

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
        self.setWindowTitle(f"{tr('inst_title')} — {APP_NAME}")
        self._title_lbl.setText(tr("inst_title"))
        self._sub_lbl.setText(tr("inst_welcome"))
        self._lbl_lang.setText(tr("lbl_language"))
        self._lbl_style.setText(tr("lbl_style"))
        for i, sk in enumerate(STYLE_KEYS):
            self._style_combo.setItemText(i, tr(f"style_{sk}"))
        self._preview_title.setText(tr("inst_preview"))
        self._mini_copy_btn.setText(tr("ov_copy").strip())
        self._lbl_accent.setText(tr("lbl_accent"))
        self._lbl_dir.setText(tr("inst_install_dir"))
        self._browse_btn.setText(tr("btn_browse"))
        self._autostart_cb.setText(tr("tray_autostart"))
        self._desktop_cb.setText(tr("inst_desktop_shortcut"))
        self._cancel_btn.setText(tr("btn_cancel"))
        self._install_btn.setText(tr("inst_install_btn"))

        is_ru = self._lang == "ru"
        self._done_title.setText(tr("inst_done_title"))
        self._done_hint.setText(
            "Хотите пройти быстрое интерактивное обучение по всем функциям LumenShot или сразу запустить программу?"
            if is_ru
            else "Would you like to view the quick interactive tutorial covering all LumenShot features, or skip straight to the app?"
        )
        self._btn_tutorial_launch.setText("Пройти обучение и запустить" if is_ru else "View Tutorial & Launch")
        self._btn_skip_launch.setText("Пропустить обучение" if is_ru else "Skip Tutorial & Launch")
        self._btn_close_only.setText(tr("btn_close"))

    def _apply_live_theme(self) -> None:
        tokens = get_theme_tokens(self._style, self._accent, 92)
        self.setStyleSheet(build_dialog_qss(tokens))
        self.setWindowIcon(create_app_icon(self._style, self._accent))
        self._logo.setPixmap(create_app_pixmap(42, style=self._style, accent=self._accent))
        self._mini_bar.setStyleSheet(build_toolbar_qss(tokens))
        self._mini_copy_btn.setIcon(make_tool_icon("copy", "#FFFFFF", style=self._style, accent=self._accent))
        for icon_name, btn in self._mini_icon_btns:
            btn.setIcon(make_tool_icon(icon_name, style=self._style, accent=self._accent))
        if hasattr(self, "_instrument_showcase"):
            self._instrument_showcase.set_theme(self._style, self._accent)
        for cb in self._checkboxes:
            cb.set_accent(self._accent, self._style)
        for hx, btn in self._accent_buttons.items():
            sel = hx.upper() == self._accent.upper()
            border = "2.5px solid #FFFFFF" if sel else "1.5px solid rgba(255,255,255,0.28)"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border-radius: 12px; border: {border}; padding: 0; }}"
                f"QPushButton:hover {{ border: 2.5px solid #FFFFFF; }}"
            )

    def _browse_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("inst_install_dir"), self._dir_edit.text())
        if folder:
            self._dir_edit.setText(folder)

    def _run_install(self) -> None:
        src_exe = _get_payload_exe()
        if not src_exe.exists():
            QMessageBox.critical(self, APP_NAME, f"Payload not found:\n{src_exe}")
            return

        install_dir = Path(self._dir_edit.text().strip() or _default_install_dir())
        target_exe = install_dir / "LumenShot.exe"

        try:
            # Stop any currently running LumenShot before overwriting
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            subprocess.run(
                ["taskkill", "/F", "/IM", "LumenShot.exe"],
                capture_output=True,
                creationflags=creationflags,
            )

            install_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_exe, target_exe)

            # Save chosen preferences directly into LumenShot config (PrintScreen as default region hotkey)
            cfg = AppConfig.load()
            cfg.language = self._lang
            cfg.ui_style = self._style
            cfg.accent_color = self._accent
            cfg.autostart = self._autostart_cb.isChecked()
            cfg.hotkey_region = "PrintScreen"
            cfg.save()

            # Take over PrintScreen cleanly from Windows Snipping Tool
            disable_windows_snipping_printscreen()

            # Register in Windows Settings -> Apps -> Installed Apps
            _register_windows_uninstall(target_exe)

            # Autostart registry key
            _set_installed_autostart(target_exe, self._autostart_cb.isChecked())

            # Start Menu shortcut
            appdata = os.environ.get("APPDATA")
            if appdata:
                start_lnk = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "LumenShot.lnk"
                _create_shortcut(target_exe, start_lnk, "LumenShot — Modern Screenshots & Tools")

            # Desktop shortcut (optional)
            if self._desktop_cb.isChecked():
                desk_lnk = Path.home() / "Desktop" / "LumenShot.lnk"
                _create_shortcut(target_exe, desk_lnk, "LumenShot — Modern Screenshots & Tools")

            self._installed_exe = target_exe
            self._done_path.setText(str(target_exe))
            self._stack.setCurrentIndex(1)
        except Exception as exc:
            QMessageBox.critical(self, APP_NAME, f"Install error:\n{exc}")

    def _launch_and_close(self, with_tutorial: bool) -> None:
        if self._installed_exe and self._installed_exe.exists():
            cmd = [str(self._installed_exe)]
            if with_tutorial:
                cmd.append("--tutorial")
            subprocess.Popen(cmd, cwd=str(self._installed_exe.parent))
        self.accept()


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    wiz = SetupWizard()
    wiz.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
