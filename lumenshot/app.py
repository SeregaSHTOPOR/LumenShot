"""Main LumenShot application controller, system tray icon, and single-instance server."""

from __future__ import annotations

import gc
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QMimeData, QObject, QPoint, QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QGuiApplication, QImage, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QSystemTrayIcon

from . import APP_NAME
from .autostart import is_autostart_enabled, set_autostart
from .capture import (
    DesktopSnapshot,
    capture_active_window,
    capture_virtual_desktop,
    enumerate_visible_windows,
)
from .config import AppConfig
from .history import HistoryDialog, HistoryManager
from .hotkeys import GlobalHotkeyManager
from .i18n import set_language, tr
from .icons import create_app_icon
from .ocr import OcrResultDialog, OcrWorker
from .overlay import CaptureOverlay
from .pin_window import PinnedScreenshotWindow
from .settings_dialog import SettingsDialog
from .theme import build_menu_qss

INSTANCE_SERVER_NAME = "LumenShot_SingleInstance_v1"

TRAY_MENU_QSS = """
QMenu {
    background-color: #141927;
    color: #E2E8F0;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
    padding: 6px;
    font-family: "Segoe UI";
    font-size: 13px;
}
QMenu::item {
    padding: 7px 22px 7px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #6366F1;
    color: #FFFFFF;
}
QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 0.10);
    margin: 5px 8px;
}
"""


class LumenShotApp(QObject):
    """Coordinates system tray, global hotkeys, capture overlay, and settings."""

    def __init__(self, qt_app: QApplication, start_minimized: bool = False) -> None:
        super().__init__()
        self._qt_app = qt_app
        self._qt_app.setQuitOnLastWindowClosed(False)
        self._qt_app.setApplicationName(APP_NAME)
        self._qt_app.setWindowIcon(create_app_icon())

        self._config = AppConfig.load()
        set_language(self._config.language)
        # Sync autostart flag with real registry state on startup
        self._config.autostart = is_autostart_enabled()

        self._overlay: Optional[CaptureOverlay] = None
        self._settings_dlg: Optional[SettingsDialog] = None
        self._history_dlg: Optional[HistoryDialog] = None
        self._tutorial_dlg = None
        self._history = HistoryManager()
        self._pinned_windows: List[PinnedScreenshotWindow] = []
        self._ocr_workers: List[OcrWorker] = []
        self._ocr_dialogs: List[OcrResultDialog] = []
        self._qr_dialogs: List[object] = []
        self._preview_toasts: List[object] = []
        self._measure_windows: dict[str, object] = {}
        self._recorder = None
        self._scroller = None
        self._hotkeys = GlobalHotkeyManager(self._qt_app)
        self._hotkeys.triggered.connect(self._on_hotkey_triggered)

        self._server = QLocalServer(self)
        self._setup_single_instance_server()
        self._setup_tray()
        self._apply_hotkeys(notify_conflicts=not start_minimized)

        if not start_minimized and self._config.show_notifications:
            hk = self._config.hotkey_region or "клик по иконке в трее"
            QTimer.singleShot(
                400,
                lambda: self._notify(
                    f"{APP_NAME} запущен в трее",
                    f"Нажмите {hk} или кликните по иконке в трее для скриншота.",
                ),
            )

    def _setup_single_instance_server(self) -> None:
        QLocalServer.removeServer(INSTANCE_SERVER_NAME)
        self._server.listen(INSTANCE_SERVER_NAME)
        self._server.newConnection.connect(self._on_peer_connection)

    def _on_peer_connection(self) -> None:
        sock = self._server.nextPendingConnection()
        if sock is None:
            return
        sock.readyRead.connect(lambda: self._handle_peer_message(sock))

    def _handle_peer_message(self, sock: QLocalSocket) -> None:
        data = bytes(sock.readAll()).decode("utf-8", errors="ignore").strip()
        sock.disconnectFromServer()
        if data == "SHOW_SETTINGS":
            self.open_settings()
        else:
            self.start_region_capture()

    def _setup_tray(self) -> None:
        self._tray = QSystemTrayIcon(create_app_icon(), self)
        self._tray.setToolTip(f"{APP_NAME}")

        menu = QMenu()
        self._tray_menu = menu

        self._act_region = QAction("", menu)
        self._act_region.triggered.connect(self.start_region_capture)
        menu.addAction(self._act_region)

        self._act_full = QAction("", menu)
        self._act_full.triggered.connect(self.capture_fullscreen_quick)
        menu.addAction(self._act_full)

        self._act_win = QAction("", menu)
        self._act_win.triggered.connect(self.capture_window_quick)
        menu.addAction(self._act_win)

        self._act_repeat = QAction("", menu)
        self._act_repeat.triggered.connect(self.capture_repeat_last_region)
        menu.addAction(self._act_repeat)

        self._tools_menu = menu.addMenu("")
        self._act_ruler = QAction("", self._tools_menu)
        self._act_ruler.triggered.connect(lambda: self.toggle_measure_tool("ruler"))
        self._tools_menu.addAction(self._act_ruler)
        self._act_magnifier = QAction("", self._tools_menu)
        self._act_magnifier.triggered.connect(lambda: self.toggle_measure_tool("magnifier"))
        self._tools_menu.addAction(self._act_magnifier)
        self._act_protractor = QAction("", self._tools_menu)
        self._act_protractor.triggered.connect(lambda: self.toggle_measure_tool("protractor"))
        self._tools_menu.addAction(self._act_protractor)
        self._act_picker = QAction("", self._tools_menu)
        self._act_picker.triggered.connect(lambda: self.toggle_measure_tool("picker"))
        self._tools_menu.addAction(self._act_picker)

        menu.addSeparator()

        self._act_history = QAction("", menu)
        self._act_history.triggered.connect(self.open_history)
        menu.addAction(self._act_history)

        self._act_folder = QAction("", menu)
        self._act_folder.triggered.connect(self.open_screenshots_folder)
        menu.addAction(self._act_folder)

        self._act_settings = QAction("", menu)
        self._act_settings.triggered.connect(self.open_settings)
        menu.addAction(self._act_settings)

        self._act_tutorial = QAction("Обучение..." if self._config.language == "ru" else "Tutorial...", menu)
        self._act_tutorial.triggered.connect(self.open_tutorial)
        menu.addAction(self._act_tutorial)

        self._act_autostart = QAction("", menu)
        self._act_autostart.setCheckable(True)
        self._act_autostart.setChecked(self._config.autostart)
        self._act_autostart.triggered.connect(self._toggle_autostart_from_tray)
        menu.addAction(self._act_autostart)

        menu.addSeparator()

        self._act_quit = QAction("", menu)
        self._act_quit.triggered.connect(self.quit_app)
        menu.addAction(self._act_quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()
        self._refresh_menu_labels()

    def _refresh_menu_labels(self) -> None:
        icon = create_app_icon(self._config.ui_style, self._config.accent_color)
        self._tray.setIcon(icon)
        self._qt_app.setWindowIcon(icon)
        menu_qss = build_menu_qss(self._config.theme())
        self._tray_menu.setStyleSheet(menu_qss)
        self._tools_menu.setStyleSheet(menu_qss)

        r_hk = f"  ({self._config.hotkey_region})" if self._config.hotkey_region else ""
        f_hk = f"  ({self._config.hotkey_fullscreen})" if self._config.hotkey_fullscreen else ""
        w_hk = f"  ({self._config.hotkey_window})" if self._config.hotkey_window else ""
        rep_hk = f"  ({self._config.hotkey_repeat_region})" if self._config.hotkey_repeat_region else ""
        rul_hk = f"  ({self._config.hotkey_ruler})" if self._config.hotkey_ruler else ""
        mag_hk = f"  ({self._config.hotkey_magnifier})" if self._config.hotkey_magnifier else ""
        pro_hk = f"  ({self._config.hotkey_protractor})" if self._config.hotkey_protractor else ""
        pic_hk = f"  ({self._config.hotkey_color_picker})" if self._config.hotkey_color_picker else ""

        self._act_region.setText(f"{tr('tray_region')}{r_hk}")
        self._act_full.setText(f"{tr('tray_fullscreen')}{f_hk}")
        self._act_win.setText(f"{tr('tray_window')}{w_hk}")
        self._act_repeat.setText(f"{tr('tray_repeat')}{rep_hk}")
        self._tools_menu.setTitle(tr("tray_tools"))
        self._tools_menu.menuAction().setVisible(self._config.enable_screen_tools)
        self._act_ruler.setText(f"{tr('tray_ruler')}{rul_hk}")
        self._act_magnifier.setText(f"{tr('tray_magnifier')}{mag_hk}")
        self._act_protractor.setText(f"{tr('tray_protractor')}{pro_hk}")
        self._act_picker.setText(f"{tr('tray_color_picker')}{pic_hk}")
        self._act_history.setText(tr("tray_history"))
        self._act_history.setVisible(self._config.enable_history)
        self._act_folder.setText(tr("tray_folder"))
        self._act_settings.setText(tr("tray_settings"))
        self._act_tutorial.setText("Обучение..." if self._config.language == "ru" else "Tutorial...")
        self._act_autostart.setText(tr("tray_autostart"))
        self._act_autostart.setChecked(self._config.autostart)
        self._act_quit.setText(tr("tray_quit"))

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self._config.tray_click_action == "settings":
                self.open_settings()
            else:
                QTimer.singleShot(80, self.start_region_capture)

    def _toggle_autostart_from_tray(self, checked: bool) -> None:
        ok = set_autostart(checked)
        if ok:
            self._config.autostart = checked
            self._config.save()
        else:
            self._act_autostart.setChecked(self._config.autostart)

    def _apply_hotkeys(self, notify_conflicts: bool = False) -> None:
        self._hotkeys.unregister_all()
        conflicts = []
        bindings = [
            ("region", self._config.hotkey_region, "Скриншот области"),
            ("fullscreen", self._config.hotkey_fullscreen, "Весь экран"),
            ("window", self._config.hotkey_window, "Активное окно"),
            ("repeat", self._config.hotkey_repeat_region, "Повтор области"),
        ]
        if self._config.enable_screen_tools:
            bindings.extend(
                [
                    ("ruler", self._config.hotkey_ruler, "Линейка"),
                    ("magnifier", self._config.hotkey_magnifier, "Лупа"),
                    ("protractor", self._config.hotkey_protractor, "Транспортир"),
                    ("picker", self._config.hotkey_color_picker, "Пипетка"),
                ]
            )
        for action, hk, label in bindings:
            ok, msg = self._hotkeys.register(action, hk)
            if not ok and hk:
                conflicts.append(f"{label} ({hk})")

        self._refresh_menu_labels()

        if conflicts and notify_conflicts:
            self._notify(
                "Конфликт горячих клавиш",
                "Не удалось занять: "
                + ", ".join(conflicts)
                + ". Выберите другую клавишу в Настройках.",
            )

    def _on_hotkey_triggered(self, action: str) -> None:
        if action == "region":
            self.start_region_capture()
        elif action == "fullscreen":
            self.capture_fullscreen_quick()
        elif action == "window":
            self.capture_window_quick()
        elif action == "repeat":
            self.capture_repeat_last_region()
        elif action in ("ruler", "magnifier", "protractor", "picker"):
            if self._config.enable_screen_tools:
                self.toggle_measure_tool(action)

    # --- Capture Actions ---
    def _wire_overlay(self, overlay: CaptureOverlay) -> None:
        overlay.copy_requested.connect(self._handle_copy)
        overlay.save_as_requested.connect(self._handle_save_as)
        overlay.quick_save_requested.connect(self._handle_quick_save)
        overlay.print_requested.connect(self._handle_print)
        overlay.pin_requested.connect(self._handle_pin)
        overlay.ocr_requested.connect(self._handle_ocr)
        overlay.qr_requested.connect(self._handle_qr)
        overlay.record_requested.connect(self._handle_record)
        overlay.scroll_requested.connect(self._handle_scroll_capture)
        overlay.closed.connect(self._on_overlay_closed)

    def start_region_capture(self) -> None:
        if self._overlay is not None:
            self._overlay.activateWindow()
            return

        snapshot = capture_virtual_desktop()
        if snapshot.pixmap.isNull():
            return

        win_rects = (
            enumerate_visible_windows(snapshot.virtual_rect)
            if self._config.smart_window_snap
            else []
        )
        overlay = CaptureOverlay(snapshot, self._config, window_rects=win_rects)
        self._wire_overlay(overlay)
        self._overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def edit_image_in_overlay(self, image: QImage) -> None:
        """Open an existing image (from History or Pin) directly in the annotation overlay."""
        if image.isNull():
            return
        if self._overlay is not None:
            self._overlay.close()

        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        sg = screen.geometry()
        dpr = float(screen.devicePixelRatio())

        # Fit image comfortably inside primary screen
        img_log_w = max(40, int(round(image.width() / dpr)))
        img_log_h = max(40, int(round(image.height() / dpr)))
        max_w = int(sg.width() * 0.82)
        max_h = int(sg.height() * 0.80)
        scale = min(1.0, max_w / max(1, img_log_w), max_h / max(1, img_log_h))
        disp_w = max(40, int(round(img_log_w * scale)))
        disp_h = max(40, int(round(img_log_h * scale)))

        canvas = QPixmap(QSize(int(round(sg.width() * dpr)), int(round(sg.height() * dpr))))
        canvas.setDevicePixelRatio(dpr)
        canvas.fill(QColor("#0B0F19"))

        sel = QRect(
            (sg.width() - disp_w) // 2,
            (sg.height() - disp_h) // 2,
            disp_w,
            disp_h,
        )
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(sel, image)
        p.end()

        snap = DesktopSnapshot(pixmap=canvas, virtual_rect=sg, dpr=dpr)
        overlay = CaptureOverlay(
            snap,
            self._config,
            window_rects=[],
            initial_selection=sel,
            allow_record=False,
        )
        self._wire_overlay(overlay)
        self._overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def capture_repeat_last_region(self) -> None:
        reg = self._config.last_region
        if not isinstance(reg, list) or len(reg) != 4:
            self._notify("Повтор области", "Сначала выделите область хотя бы один раз.")
            return
        x, y, w, h = [int(v) for v in reg]
        if w < 5 or h < 5:
            self._notify("Повтор области", "Сохранённая область слишком мала.")
            return
        snap = capture_virtual_desktop()
        if snap.pixmap.isNull():
            return
        img = snap.crop_logical(QRect(x, y, w, h))
        if img.isNull():
            self._notify("Повтор области", "Не удалось захватить последнюю область.")
            return
        self._handle_quick_save(img)

    def _on_overlay_closed(self) -> None:
        self._overlay = None
        QTimer.singleShot(150, gc.collect)

    def capture_fullscreen_quick(self) -> None:
        snap = capture_virtual_desktop()
        if snap.pixmap.isNull():
            return
        img = snap.pixmap.toImage()
        self._handle_quick_save(img)

    def capture_window_quick(self) -> None:
        img = capture_active_window()
        if img.isNull():
            return
        self._handle_quick_save(img)

    # --- Output Handlers ---
    def _record_history(self, image: QImage) -> None:
        if not self._config.enable_history:
            return
        self._history.add(image)
        if self._history_dlg is not None and self._history_dlg.isVisible():
            self._history_dlg.refresh()

    def _show_quick_preview(self, image: QImage, saved_path: Optional[Path] = None) -> None:
        if not self._config.enable_quick_preview or image.isNull():
            return
        from .quick_preview import QuickPreviewToast

        for old in list(self._preview_toasts):
            if hasattr(old, "close"):
                old.close()  # type: ignore[attr-defined]
        toast = QuickPreviewToast(
            image,
            self._config.theme(),
            saved_path=saved_path,
            enable_pin=self._config.enable_pin,
        )
        toast.copy_requested.connect(lambda img: self._handle_copy(img, record=False, show_preview=False))
        toast.pin_requested.connect(lambda img: self._handle_pin(img, pos=None, record=False))
        toast.edit_requested.connect(self.edit_image_in_overlay)
        toast.save_requested.connect(lambda img: self._handle_save_as(img, record=False))
        toast.closed.connect(lambda t: self._preview_toasts.remove(t) if t in self._preview_toasts else None)
        self._preview_toasts.append(toast)
        toast.show()
        toast.raise_()

    def _handle_copy(self, image: QImage, record: bool = True, show_preview: bool = True) -> None:
        QApplication.clipboard().setImage(image)
        if record:
            self._record_history(image)
        if show_preview:
            self._show_quick_preview(image)
        self._notify("Скопировано в буфер обмена", f"Размер: {image.width()} × {image.height()} px")

    def _handle_pin(self, image: QImage, pos: Optional[QPoint] = None, record: bool = True) -> None:
        if image.isNull() or not self._config.enable_pin:
            return
        if record:
            self._record_history(image)
        pin_win = PinnedScreenshotWindow(image, initial_pos=pos, tokens=self._config.theme())
        pin_win.save_requested.connect(lambda img: self._handle_save_as(img, record=False))
        pin_win.ocr_requested.connect(self._handle_ocr)
        pin_win.edit_requested.connect(self.edit_image_in_overlay)
        pin_win.closed.connect(self._on_pin_closed)
        self._pinned_windows.append(pin_win)
        pin_win.show()
        pin_win.raise_()

    def _on_pin_closed(self, win: object) -> None:
        if win in self._pinned_windows:
            self._pinned_windows.remove(win)  # type: ignore[arg-type]

    def _handle_ocr(self, image: QImage) -> None:
        if image.isNull() or not self._config.enable_ocr:
            return
        dlg = OcrResultDialog(tokens=self._config.theme())
        dlg.text_copied.connect(
            lambda txt: self._notify(
                "Текст скопирован в буфер",
                (txt.replace("\n", " ")[:90] + "…") if len(txt) > 90 else txt.replace("\n", " "),
            )
        )
        dlg.finished.connect(lambda _res, d=dlg: self._on_ocr_dialog_closed(d))
        self._ocr_dialogs.append(dlg)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

        worker = OcrWorker(image, self)
        worker.finished_ocr.connect(
            lambda ok, txt, w=worker, d=dlg: self._on_ocr_finished(ok, txt, w, d)
        )
        self._ocr_workers.append(worker)
        worker.start()

    def _on_ocr_dialog_closed(self, dlg: OcrResultDialog) -> None:
        if dlg in self._ocr_dialogs:
            self._ocr_dialogs.remove(dlg)
        dlg.deleteLater()

    def _on_ocr_finished(
        self, ok: bool, text: str, worker: OcrWorker, dlg: OcrResultDialog
    ) -> None:
        if worker in self._ocr_workers:
            self._ocr_workers.remove(worker)
        worker.deleteLater()
        if dlg in self._ocr_dialogs:
            dlg.set_result(ok, text)

    def _handle_qr(self, image: QImage) -> None:
        if image.isNull() or not self._config.enable_qr:
            return
        # Lazy import to keep idle RAM minimal
        from .qr_scanner import QrResultDialog, decode_qr_from_qimage

        ok, results = decode_qr_from_qimage(image)
        dlg = QrResultDialog(ok, results, tokens=self._config.theme())
        dlg.text_copied.connect(
            lambda txt: self._notify(
                "QR скопирован в буфер",
                (txt[:90] + "…") if len(txt) > 90 else txt,
            )
        )
        dlg.finished.connect(lambda _res, d=dlg: self._on_qr_dialog_closed(d))
        self._qr_dialogs.append(dlg)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_qr_dialog_closed(self, dlg: object) -> None:
        if dlg in self._qr_dialogs:
            self._qr_dialogs.remove(dlg)
        if hasattr(dlg, "deleteLater"):
            dlg.deleteLater()

    def _handle_record(self, region_global: QRect) -> None:
        if self._recorder is not None:
            self._notify("Запись уже идёт", "Остановите текущую запись перед запуском новой.")
            return
        # Lazy import to keep idle RAM minimal
        from .recorder import RegionRecorder

        rec = RegionRecorder(region_global, self._config, self)
        rec.recording_finished.connect(self._on_record_finished)
        self._recorder = rec
        rec.start()

    def _on_record_finished(self, ok: bool, msg: str) -> None:
        if self._recorder is not None:
            self._recorder.deleteLater()
            self._recorder = None
        QTimer.singleShot(200, gc.collect)
        if ok:
            self._notify("Запись сохранена", msg)
        elif msg != "Запись отменена":
            self._notify("Запись экрана", msg)

    def _handle_scroll_capture(self, region_global: QRect) -> None:
        if self._scroller is not None or not self._config.enable_scrolling:
            return
        from .scrolling_capture import ScrollingCaptureController

        sc = ScrollingCaptureController(region_global, self._config.theme(), self)
        sc.finished_capture.connect(self._on_scroll_finished)
        sc.cancelled.connect(self._on_scroll_cancelled)
        self._scroller = sc
        sc.start()

    def _on_scroll_finished(self, image: QImage) -> None:
        if self._scroller is not None:
            self._scroller.deleteLater()
            self._scroller = None
        QTimer.singleShot(200, gc.collect)
        if not image.isNull():
            self._handle_quick_save(image)

    def _on_scroll_cancelled(self) -> None:
        if self._scroller is not None:
            self._scroller.deleteLater()
            self._scroller = None
        QTimer.singleShot(200, gc.collect)

    def _build_filename(self, ext: str) -> str:
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        prefix = self._config.filename_prefix or "LumenShot"
        return f"{prefix}_{stamp}.{ext.lower()}"

    def _save_image_to_path(self, image: QImage, path: Path) -> bool:
        ext = path.suffix.lstrip(".").upper()
        fmt = "JPEG" if ext in ("JPG", "JPEG") else ("WEBP" if ext == "WEBP" else "PNG")
        quality = self._config.jpeg_quality if fmt in ("JPEG", "WEBP") else -1
        return bool(image.save(str(path), fmt, quality))

    def _handle_quick_save(self, image: QImage) -> None:
        save_dir = self._config.ensure_save_dir()
        fmt = (self._config.image_format or "PNG").upper()
        ext = "jpg" if fmt == "JPEG" else fmt.lower()
        target = save_dir / self._build_filename(ext)

        if self._save_image_to_path(image, target):
            self._record_history(image)
            if self._config.copy_as_file_on_quick_save:
                mime = QMimeData()
                mime.setUrls([QUrl.fromLocalFile(str(target))])
                mime.setImageData(image)
                QApplication.clipboard().setMimeData(mime)
            elif self._config.copy_on_quick_save:
                QApplication.clipboard().setImage(image)
            self._show_quick_preview(image, saved_path=target)
            extra = " и скопирован в буфер" if (self._config.copy_on_quick_save or self._config.copy_as_file_on_quick_save) else ""
            self._notify("Скриншот сохранён" + extra, str(target))
        else:
            self._notify("Ошибка сохранения", f"Не удалось записать файл: {target}")

    def _handle_save_as(self, image: QImage, record: bool = True) -> None:
        save_dir = self._config.ensure_save_dir()
        fmt = (self._config.image_format or "PNG").upper()
        ext = "jpg" if fmt == "JPEG" else fmt.lower()
        default_path = str(save_dir / self._build_filename(ext))

        file_path, _ = QFileDialog.getSaveFileName(
            None,
            "Сохранить скриншот",
            default_path,
            "PNG изображение (*.png);;JPEG изображение (*.jpg *.jpeg);;WebP изображение (*.webp)",
        )
        if not file_path:
            return
        target = Path(file_path)
        if self._save_image_to_path(image, target):
            if record:
                self._record_history(image)
            self._notify("Скриншот сохранён", str(target))
        else:
            self._notify("Ошибка сохранения", f"Не удалось записать файл: {target}")

    def _handle_print(self, image: QImage) -> None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        dlg = QPrintDialog(printer)
        dlg.setWindowTitle(f"Печать — {APP_NAME}")
        if dlg.exec() == QPrintDialog.DialogCode.Accepted:
            painter = QPainter(printer)
            rect = painter.viewport()
            scaled = image.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (rect.width() - scaled.width()) // 2
            y = (rect.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)
            painter.end()

    # --- Utility / UI ---
    def toggle_measure_tool(self, kind: str) -> None:
        """Toggle a lazy-loaded floating on-screen Ruler, Level, or Protractor (0 idle RAM)."""
        existing = self._measure_windows.get(kind)
        if existing is not None:
            existing.close()  # type: ignore[attr-defined]
            return

        if kind == "picker":
            from .color_picker import ColorPickerDialog

            win = ColorPickerDialog(self._config)
        else:
            from .measure_tools import (
                FloatingMagnifierWindow,
                FloatingProtractorWindow,
                FloatingRulerWindow,
            )

            cls_map = {
                "ruler": FloatingRulerWindow,
                "magnifier": FloatingMagnifierWindow,
                "protractor": FloatingProtractorWindow,
            }
            cls = cls_map.get(kind)
            if cls is None:
                return
            win = cls(tokens=self._config.theme())
        win.closed.connect(lambda _w, k=kind: self._on_measure_tool_closed(k))
        self._measure_windows[kind] = win
        win.show()
        win.raise_()
        win.activateWindow()

    def open_first_run_wizard(self) -> None:
        """Show the First-Run Personalization Wizard (Language, Style + Live Preview, Video Guide choice)."""
        from .first_run import FirstRunWizard

        wiz = FirstRunWizard(self._config)
        wiz.completed.connect(self._on_first_run_completed)
        wiz.finished.connect(lambda: wiz.deleteLater())
        self._first_run_dlg = wiz
        wiz.show()
        wiz.raise_()
        wiz.activateWindow()

    def _on_first_run_completed(self, show_tutorial: bool) -> None:
        self._first_run_dlg = None
        set_language(self._config.language)
        self._refresh_menu_labels()
        if show_tutorial:
            self.open_tutorial()

    def open_tutorial(self) -> None:
        if self._tutorial_dlg is not None:
            self._tutorial_dlg.raise_()
            self._tutorial_dlg.activateWindow()
            return
        from .tutorial import TutorialDialog

        dlg = TutorialDialog(self._config)
        dlg.finished.connect(self._on_tutorial_closed)
        self._tutorial_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_tutorial_closed(self) -> None:
        if self._tutorial_dlg is not None:
            self._tutorial_dlg.deleteLater()
            self._tutorial_dlg = None
        QTimer.singleShot(150, gc.collect)

    def _on_measure_tool_closed(self, kind: str) -> None:
        self._measure_windows.pop(kind, None)
        QTimer.singleShot(150, gc.collect)

    def open_history(self) -> None:
        if self._history_dlg is not None:
            self._history_dlg.refresh()
            self._history_dlg.raise_()
            self._history_dlg.activateWindow()
            return

        dlg = HistoryDialog(self._history, tokens=self._config.theme())
        dlg.copy_requested.connect(lambda img: self._handle_copy(img, record=False))
        dlg.pin_requested.connect(lambda img: self._handle_pin(img, pos=None, record=False))
        dlg.ocr_requested.connect(self._handle_ocr)
        dlg.edit_requested.connect(self._edit_from_history)
        dlg.save_requested.connect(lambda img: self._handle_save_as(img, record=False))
        dlg.finished.connect(self._on_history_closed)
        self._history_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _edit_from_history(self, image: QImage) -> None:
        if self._history_dlg is not None:
            self._history_dlg.hide()
        self.edit_image_in_overlay(image)

    def _on_history_closed(self) -> None:
        self._history_dlg = None

    def open_screenshots_folder(self) -> None:
        folder = self._config.ensure_save_dir()
        os.startfile(str(folder))

    def open_settings(self) -> None:
        if self._settings_dlg is not None:
            self._settings_dlg.raise_()
            self._settings_dlg.activateWindow()
            return

        statuses = {
            "region": self._hotkeys.get_status("region"),
            "fullscreen": self._hotkeys.get_status("fullscreen"),
            "window": self._hotkeys.get_status("window"),
            "repeat": self._hotkeys.get_status("repeat"),
            "ruler": self._hotkeys.get_status("ruler"),
            "magnifier": self._hotkeys.get_status("magnifier"),
            "protractor": self._hotkeys.get_status("protractor"),
            "picker": self._hotkeys.get_status("picker"),
        }
        # Temporarily unregister global hotkeys while Settings is open so the user
        # can freely re-record any currently bound key combination.
        self._hotkeys.unregister_all()
        dlg = SettingsDialog(self._config, statuses)
        dlg.settings_applied.connect(self._on_settings_applied)
        dlg.finished.connect(self._on_settings_closed)
        self._settings_dlg = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_settings_applied(self) -> None:
        set_language(self._config.language)
        set_autostart(self._config.autostart)
        self._apply_hotkeys(notify_conflicts=True)
        self._notify("Настройки сохранены", "Изменения успешно применены.")

    def _on_settings_closed(self, result: int = 0) -> None:
        self._settings_dlg = None
        if result == 0:
            # Dialog was cancelled — restore previous global hotkeys silently
            self._apply_hotkeys(notify_conflicts=False)

    def _notify(self, title: str, message: str) -> None:
        if not self._config.show_notifications:
            return
        self._tray.showMessage(title, message, create_app_icon(), 2800)

    def quit_app(self) -> None:
        self._hotkeys.shutdown()
        self._server.close()
        self._tray.hide()
        self._qt_app.quit()


def notify_existing_instance(message: str = "SHOW_CAPTURE") -> bool:
    """If another instance of LumenShot is running, signal it and return True."""
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_SERVER_NAME)
    if sock.waitForConnected(250):
        sock.write(message.encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(250)
        sock.disconnectFromServer()
        return True
    return False
