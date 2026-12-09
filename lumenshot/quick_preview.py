"""Floating macOS/CleanShot-style Drag & Drop mini-preview card."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QMimeData, QPoint, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDrag, QImage, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import make_tool_icon
from .theme import ThemeTokens, build_toolbar_qss


class _DragThumbLabel(QLabel):
    """Draggable thumbnail that initiates a native file QDrag into Telegram/Discord/Browser."""

    def __init__(self, file_path: Path, pixmap: QPixmap, parent: QWidget) -> None:
        super().__init__(parent)
        self._file_path = file_path
        self._pixmap = pixmap
        self._press_pos = QPoint()
        self.setPixmap(pixmap)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("Перетащите мышкой в Telegram, Discord или браузер")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        if (event.position().toPoint() - self._press_pos).manhattanLength() < 8:
            return
        if not self._file_path.exists():
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self._file_path))])
        drag.setMimeData(mime)
        drag.setPixmap(
            self._pixmap.scaled(120, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )
        drag.exec(Qt.DropAction.CopyAction)


class QuickPreviewToast(QFrame):
    """Bottom-right floating preview card with Drag & Drop + quick actions."""

    copy_requested = Signal(QImage)
    pin_requested = Signal(QImage)
    edit_requested = Signal(QImage)
    save_requested = Signal(QImage)
    closed = Signal(object)

    def __init__(
        self,
        image: QImage,
        tokens: ThemeTokens,
        saved_path: Optional[Path] = None,
        enable_pin: bool = True,
    ) -> None:
        super().__init__(None)
        self._image = image.copy()
        self._tokens = tokens
        self._temp_file: Optional[Path] = None

        if saved_path is not None and saved_path.exists():
            self._drag_path = saved_path
        else:
            tmp = Path(tempfile.gettempdir()) / "LumenShot_DragPreview.png"
            self._image.save(str(tmp), "PNG")
            self._drag_path = tmp
            self._temp_file = tmp

        self.setObjectName("FloatingBar")
        self.setStyleSheet(build_toolbar_qss(tokens))
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        pm = QPixmap.fromImage(self._image).scaled(
            232, 138, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        thumb = _DragThumbLabel(self._drag_path, pm, self)
        thumb.setFixedSize(236, 142)
        thumb.setStyleSheet("background-color: rgba(0,0,0,90); border-radius: 8px;")
        lay.addWidget(thumb)

        hint = QLabel(f"↕ Перетащите  •  {self._image.width()}×{self._image.height()}", self)
        hint.setStyleSheet(f"color: {tokens.muted}; font-size: 11px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(4)

        copy_btn = QPushButton(self)
        copy_btn.setFixedSize(32, 30)
        copy_btn.setToolTip("Копировать")
        copy_btn.setIcon(make_tool_icon("copy"))
        copy_btn.setIconSize(QSize(17, 17))
        copy_btn.clicked.connect(lambda: self.copy_requested.emit(self._image))
        row.addWidget(copy_btn)

        edit_btn = QPushButton(self)
        edit_btn.setFixedSize(32, 30)
        edit_btn.setToolTip("Редактировать")
        edit_btn.setIcon(make_tool_icon("edit", "#A5B4FC"))
        edit_btn.setIconSize(QSize(17, 17))
        edit_btn.clicked.connect(lambda: (self.edit_requested.emit(self._image), self.close()))
        row.addWidget(edit_btn)

        if enable_pin:
            pin_btn = QPushButton(self)
            pin_btn.setFixedSize(32, 30)
            pin_btn.setToolTip("Закрепить поверх окон")
            pin_btn.setIcon(make_tool_icon("pin", "#38BDF8"))
            pin_btn.setIconSize(QSize(17, 17))
            pin_btn.clicked.connect(lambda: (self.pin_requested.emit(self._image), self.close()))
            row.addWidget(pin_btn)

        save_btn = QPushButton(self)
        save_btn.setFixedSize(32, 30)
        save_btn.setToolTip("Сохранить как...")
        save_btn.setIcon(make_tool_icon("save"))
        save_btn.setIconSize(QSize(17, 17))
        save_btn.clicked.connect(lambda: (self.save_requested.emit(self._image), self.close()))
        row.addWidget(save_btn)

        row.addStretch()

        close_btn = QPushButton(self)
        close_btn.setObjectName("CloseAction")
        close_btn.setFixedSize(30, 30)
        close_btn.setIcon(make_tool_icon("close", "#F87171"))
        close_btn.setIconSize(QSize(15, 15))
        close_btn.clicked.connect(self.close)
        row.addWidget(close_btn)
        lay.addLayout(row)

        self.adjustSize()
        screen = QApplication.primaryScreen()
        if screen is not None:
            ag = screen.availableGeometry()
            self.move(ag.right() - self.width() - 18, ag.bottom() - self.height() - 18)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.close)
        self._dismiss_timer.start(4800)

    def enterEvent(self, event) -> None:
        self._dismiss_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._dismiss_timer.start(2200)
        super().leaveEvent(event)

    def closeEvent(self, event) -> None:
        self._dismiss_timer.stop()
        self.closed.emit(self)
        super().closeEvent(event)
