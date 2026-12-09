"""Clean Windows uninstaller invoked from Settings -> Installed Apps via --uninstall."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import winreg
except ImportError:  # pragma: no cover
    winreg = None

from PySide6.QtWidgets import QMessageBox

from . import APP_NAME
from .autostart import APP_REG_NAME, RUN_KEY_PATH
from .config import get_config_dir

UNINSTALL_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\LumenShot"


def run_uninstall(quiet: bool = False) -> int:
    """Uninstall LumenShot cleanly: registry keys, shortcuts, running process, and install folder."""
    if not quiet:
        res = QMessageBox.question(
            None,
            f"Удаление {APP_NAME}",
            f"Вы действительно хотите полностью удалить {APP_NAME} с компьютера?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res != QMessageBox.StandardButton.Yes:
            return 0

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    my_pid = os.getpid()

    # 1. Stop any other running LumenShot.exe instances (excluding self)
    try:
        subprocess.run(
            ["taskkill", "/F", "/FI", f"PID ne {my_pid}", "/IM", "LumenShot.exe"],
            capture_output=True,
            creationflags=creationflags,
        )
    except Exception:
        pass

    # 2. Remove Autostart & Uninstall registry entries
    if winreg is not None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
                try:
                    winreg.DeleteValue(key, APP_REG_NAME)
                except FileNotFoundError:
                    pass
        except OSError:
            pass

        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY_PATH)
        except OSError:
            pass

    # 3. Remove Desktop & Start Menu shortcuts
    shortcuts = [Path.home() / "Desktop" / "LumenShot.lnk"]
    appdata = os.environ.get("APPDATA")
    if appdata:
        shortcuts.append(Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "LumenShot.lnk")
    for lnk in shortcuts:
        try:
            lnk.unlink(missing_ok=True)
        except OSError:
            pass

    # 4. Clean %APPDATA%\LumenShot config & history
    try:
        cfg_dir = get_config_dir()
        if cfg_dir.exists():
            shutil.rmtree(cfg_dir, ignore_errors=True)
    except Exception:
        pass

    # 5. If running as frozen installed EXE, schedule folder self-deletion after exit
    if getattr(sys, "frozen", False):
        install_dir = Path(sys.executable).resolve().parent
        # Safety check: only delete if folder is named LumenShot
        if install_dir.name.lower() == "lumenshot":
            cmd = f'cmd.exe /c ping 127.0.0.1 -n 3 >nul & rmdir /s /q "{install_dir}"'
            subprocess.Popen(cmd, shell=False, creationflags=creationflags)

    if not quiet:
        QMessageBox.information(
            None,
            f"Удаление {APP_NAME}",
            f"{APP_NAME} успешно удалён с вашего компьютера.",
        )
    return 0
