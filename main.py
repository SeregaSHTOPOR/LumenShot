"""Entry point for LumenShot Windows screenshot application."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from lumenshot.app import LumenShotApp, notify_existing_instance


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    qt_app = QApplication(sys.argv)

    args = set(sys.argv[1:])
    if "--uninstall" in args:
        from lumenshot.uninstaller import run_uninstall

        return run_uninstall(quiet="--quiet" in args)

    start_minimized = "--minimized" in args
    want_settings = "--settings" in args
    want_tutorial = "--tutorial" in args

    if notify_existing_instance("SHOW_SETTINGS" if want_settings else "SHOW_CAPTURE"):
        return 0

    controller = LumenShotApp(qt_app, start_minimized=start_minimized)
    if want_settings:
        controller.open_settings()
    if want_tutorial:
        controller.open_tutorial()

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
