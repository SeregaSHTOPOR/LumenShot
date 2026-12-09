"""Entry point for LumenShot Windows screenshot application."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from lumenshot.app import LumenShotApp, notify_existing_instance

APP_MUTEX_NAME = "LumenShot_AppMutex_v1"


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    qt_app = QApplication(sys.argv)

    args = set(sys.argv[1:])
    start_minimized = "--minimized" in args
    want_settings = "--settings" in args
    want_tutorial = "--tutorial" in args
    want_first_run = "--first-run" in args

    if notify_existing_instance("SHOW_SETTINGS" if want_settings else "SHOW_CAPTURE"):
        return 0

    # Create named Windows mutex so Inno Setup natively detects a running instance on update/uninstall
    _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, APP_MUTEX_NAME)

    controller = LumenShotApp(qt_app, start_minimized=start_minimized)
    if want_first_run:
        controller.open_first_run_wizard()
    elif want_settings:
        controller.open_settings()
    elif want_tutorial:
        controller.open_tutorial()

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
