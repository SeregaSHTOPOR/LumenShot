"""Offline Windows native OCR via WinRT Windows.Media.Ocr.OcrEngine."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QImage
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME
from .icons import create_app_icon
from .theme import ThemeTokens, build_dialog_qss, get_theme_tokens

OCR_DIALOG_QSS = """
QDialog {
    background-color: #0F131E;
    color: #E2E8F0;
    font-family: "Segoe UI";
    font-size: 13px;
}
QLabel#Title {
    color: #FFFFFF;
    font-size: 17px;
    font-weight: 700;
}
QLabel#Muted {
    color: #94A3B8;
    font-size: 12px;
}
QPlainTextEdit {
    background-color: #0B0F19;
    color: #F8FAFC;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
    padding: 10px 12px;
    selection-background-color: #6366F1;
}
QPlainTextEdit:focus {
    border: 1px solid #818CF8;
}
QPushButton {
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    color: #F1F5F9;
    padding: 7px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.15);
}
QPushButton:disabled {
    color: #64748B;
    background-color: rgba(255, 255, 255, 0.04);
}
QPushButton#Primary {
    background-color: #6366F1;
    border: 1px solid rgba(165, 180, 252, 0.45);
    color: #FFFFFF;
}
QPushButton#Primary:hover {
    background-color: #4F46E5;
}
"""

_PS_OCR_SCRIPT = r"""
param([string]$ImagePath)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
[void][Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await-WinRT($WinRtTask, $ResultType) {
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}

$file = Await-WinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
$stream = Await-WinRT ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await-WinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await-WinRT ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) {
    $langs = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages
    if ($langs.Count -gt 0) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($langs[0])
    }
}
if ($null -eq $engine) {
    throw "No Windows OCR language packs available."
}

$result = Await-WinRT ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = $result.Lines | ForEach-Object { $_.Text }
[Console]::Out.Write(($lines -join "`n"))
"""


def recognize_text_from_qimage(image: QImage) -> Tuple[bool, str]:
    """Run offline Windows OCR on a QImage and return (success, text_or_error)."""
    if image.isNull():
        return False, "Пустое изображение"

    tmp_img = None
    tmp_ps = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f_img:
            tmp_img = Path(f_img.name)
        if not image.save(str(tmp_img), "PNG"):
            return False, "Не удалось подготовить изображение для OCR"

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".ps1", encoding="utf-8", delete=False
        ) as f_ps:
            f_ps.write(_PS_OCR_SCRIPT)
            tmp_ps = Path(f_ps.name)

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(tmp_ps),
                str(tmp_img),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=creationflags,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Ошибка Windows OCR").strip()
            return False, err[:240]

        text = proc.stdout.strip()
        if not text:
            return False, "Текст на изображении не найден"
        return True, text
    except subprocess.TimeoutExpired:
        return False, "Превышено время ожидания OCR"
    except Exception as exc:
        return False, str(exc)
    finally:
        for p in (tmp_img, tmp_ps):
            if p and p.exists():
                try:
                    os.unlink(p)
                except OSError:
                    pass


class OcrWorker(QThread):
    """Background thread for non-blocking Windows OCR."""

    finished_ocr = Signal(bool, str)

    def __init__(self, image: QImage, parent=None) -> None:
        super().__init__(parent)
        self._image = image.copy()

    def run(self) -> None:
        ok, text = recognize_text_from_qimage(self._image)
        self.finished_ocr.emit(ok, text)


class OcrResultDialog(QDialog):
    """Modern dark preview window showing recognized text before copying to clipboard."""

    text_copied = Signal(str)

    def __init__(
        self,
        tokens: ThemeTokens | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Распознавание текста (OCR) — {APP_NAME}")
        self.setWindowIcon(create_app_icon())
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.resize(520, 340)
        self.setStyleSheet(build_dialog_qss(tokens or get_theme_tokens()))

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        header = QVBoxLayout()
        header.setSpacing(2)
        title = QLabel("Распознанный текст (OCR)", self)
        title.setObjectName("Title")
        self._status_lbl = QLabel("Распознаём текст на изображении...", self)
        self._status_lbl.setObjectName("Muted")
        header.addWidget(title)
        header.addWidget(self._status_lbl)
        root.addLayout(header)

        self._editor = QPlainTextEdit(self)
        self._editor.setFont(QFont("Segoe UI", 11))
        self._editor.setPlaceholderText("Выполняется распознавание...")
        self._editor.setReadOnly(True)
        root.addWidget(self._editor, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch()

        close_btn = QPushButton("Закрыть", self)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        footer.addWidget(close_btn)

        self._copy_btn = QPushButton("Копировать текст", self)
        self._copy_btn.setObjectName("Primary")
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setEnabled(False)
        self._copy_btn.clicked.connect(self._copy_and_close)
        footer.addWidget(self._copy_btn)
        root.addLayout(footer)

    def set_result(self, ok: bool, text: str) -> None:
        self._editor.setReadOnly(False)
        if ok:
            self._editor.setPlainText(text)
            lines = len([ln for ln in text.splitlines() if ln.strip()])
            self._status_lbl.setText(
                f"Готово: {len(text)} симв. • {lines} стр. (можно отредактировать перед копированием)"
            )
            self._status_lbl.setStyleSheet("color: #34D399; font-size: 12px;")
            self._copy_btn.setEnabled(True)
            self._editor.setFocus()
        else:
            self._editor.setPlainText("")
            self._editor.setPlaceholderText(text)
            self._status_lbl.setText(text)
            self._status_lbl.setStyleSheet("color: #FBBF24; font-size: 12px;")
            self._copy_btn.setEnabled(False)

    def _copy_and_close(self) -> None:
        cursor = self._editor.textCursor()
        selected = cursor.selectedText().replace("\u2029", "\n")
        content = selected if selected.strip() else self._editor.toPlainText()
        if content:
            QApplication.clipboard().setText(content)
            self.text_copied.emit(content)
        self.accept()
