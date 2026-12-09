"""Lazy-loaded QR code scanner (zero idle RAM overhead) + dark result preview dialog."""

from __future__ import annotations

import io
import webbrowser
from typing import List, Tuple

from PySide6.QtCore import QBuffer, QIODevice, Qt, Signal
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


def decode_qr_from_qimage(image: QImage) -> Tuple[bool, List[str]]:
    """Decode QR/barcodes from a QImage using lazy-imported Pillow + pyzbar."""
    if image.isNull():
        return False, ["Пустое изображение"]
    try:
        from PIL import Image
        from pyzbar.pyzbar import decode as zbar_decode

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buf, "PNG")
        raw_bytes = bytes(buf.data())
        buf.close()

        with Image.open(io.BytesIO(raw_bytes)) as pil_img:
            decoded = zbar_decode(pil_img)

        results = []
        for obj in decoded:
            text = obj.data.decode("utf-8", errors="replace").strip()
            if text and text not in results:
                results.append(text)
        if not results:
            return False, ["QR-код на выделенной области не найден"]
        return True, results
    except Exception as exc:
        return False, [f"Ошибка сканирования QR: {exc}"]


class QrResultDialog(QDialog):
    """Dark preview dialog for decoded QR content with Copy & Open URL actions."""

    text_copied = Signal(str)

    def __init__(
        self,
        ok: bool,
        results: List[str],
        tokens: ThemeTokens | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Сканер QR-кодов — {APP_NAME}")
        self.setWindowIcon(create_app_icon())
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.resize(480, 260)
        self.setStyleSheet(build_dialog_qss(tokens or get_theme_tokens()))

        self._primary_url = ""
        if ok:
            for r in results:
                low = r.lower()
                if low.startswith("http://") or low.startswith("https://"):
                    self._primary_url = r
                    break

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("Результат сканирования QR", self)
        title.setObjectName("Title")
        status = QLabel(
            f"Найдено кодов: {len(results)}" if ok else results[0],
            self,
        )
        status.setStyleSheet(
            f"font-size: 12px; color: {'#34D399' if ok else '#FBBF24'};"
        )
        root.addWidget(title)
        root.addWidget(status)

        self._editor = QPlainTextEdit(self)
        self._editor.setFont(QFont("Segoe UI", 11))
        self._editor.setPlainText("\n".join(results) if ok else "")
        self._editor.setPlaceholderText("" if ok else results[0])
        root.addWidget(self._editor, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)

        if self._primary_url:
            open_btn = QPushButton("Открыть ссылку", self)
            open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            open_btn.clicked.connect(self._open_url)
            footer.addWidget(open_btn)

        footer.addStretch()

        close_btn = QPushButton("Закрыть", self)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        footer.addWidget(close_btn)

        copy_btn = QPushButton("Копировать", self)
        copy_btn.setObjectName("Primary")
        copy_btn.setEnabled(ok)
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(self._copy_and_close)
        footer.addWidget(copy_btn)
        root.addLayout(footer)

    def _open_url(self) -> None:
        if self._primary_url:
            webbrowser.open(self._primary_url)

    def _copy_and_close(self) -> None:
        txt = self._editor.toPlainText().strip()
        if txt:
            QApplication.clipboard().setText(txt)
            self.text_copied.emit(txt)
        self.accept()
