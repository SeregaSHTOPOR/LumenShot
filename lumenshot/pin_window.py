"""Floating always-on-top pinned screenshot window (Pin to Screen)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .theme import ThemeTokens, build_menu_qss, get_theme_tokens

PIN_MENU_QSS = """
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
    padding: 6px 20px 6px 12px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #6366F1;
    color: #FFFFFF;
}
QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 0.10);
    margin: 4px 8px;
}
"""


class PinnedScreenshotWindow(QWidget):
    """Draggable, zoomable, always-on-top floating screenshot card."""

    save_requested = Signal(QImage)
    ocr_requested = Signal(QImage)
    edit_requested = Signal(QImage)
    closed = Signal(object)

    def __init__(
        self,
        image: QImage,
        initial_pos: QPoint | None = None,
        tokens: ThemeTokens | None = None,
    ) -> None:
        super().__init__(None)
        self._tokens = tokens or get_theme_tokens()
        self._image = image.copy()
        self._pixmap = QPixmap.fromImage(self._image)

        # Compute logical base size respecting primary screen DPR
        screen = QApplication.primaryScreen()
        dpr = float(screen.devicePixelRatio()) if screen else 1.0
        self._base_w = max(40, int(round(self._image.width() / dpr)))
        self._base_h = max(40, int(round(self._image.height() / dpr)))

        self._scale = 1.0
        self._opacity = 1.0
        self._dragging = False
        self._drag_offset = QPoint()

        self._hud_text = ""
        self._hud_timer = QTimer(self)
        self._hud_timer.setSingleShot(True)
        self._hud_timer.timeout.connect(self._clear_hud)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip(
            "Закреплённый скриншот • Колёсико: масштаб • Ctrl+колёсико: прозрачность • ПКМ: меню • СКМ/Esc: закрыть"
        )

        self.resize(self._base_w + 4, self._base_h + 4)
        if initial_pos is not None:
            self.move(initial_pos)
        elif screen is not None:
            sg = screen.availableGeometry()
            self.move(
                sg.center().x() - self.width() // 2,
                sg.center().y() - self.height() // 2,
            )

    def _show_hud(self, text: str) -> None:
        self._hud_text = text
        self._hud_timer.start(1000)
        self.update()

    def _clear_hud(self) -> None:
        self._hud_text = ""
        self.update()

    def _apply_scale(self, new_scale: float) -> None:
        new_scale = max(0.25, min(4.0, new_scale))
        if abs(new_scale - self._scale) < 0.001:
            return
        center = self.geometry().center()
        self._scale = new_scale
        w = max(40, int(round(self._base_w * self._scale))) + 4
        h = max(40, int(round(self._base_h * self._scale))) + 4
        self.resize(w, h)
        self.move(center.x() - w // 2, center.y() - h // 2)
        self._show_hud(f"Масштаб: {int(round(self._scale * 100))}%")

    def _copy_image(self) -> None:
        QApplication.clipboard().setImage(self._image)
        self._show_hud("Скопировано!")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.close()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._copy_image()

    def wheelEvent(self, event: QWheelEvent) -> None:
        step = 1 if event.angleDelta().y() > 0 else -1
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._opacity = max(0.2, min(1.0, self._opacity + step * 0.1))
            self.setWindowOpacity(self._opacity)
            self._show_hud(f"Прозрачность: {int(round(self._opacity * 100))}%")
        else:
            factor = 1.1 if step > 0 else 1 / 1.1
            self._apply_scale(self._scale * factor)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if key == Qt.Key.Key_Escape:
            self.close()
        elif ctrl and key == Qt.Key.Key_C:
            self._copy_image()
        elif ctrl and key == Qt.Key.Key_S:
            self.save_requested.emit(self._image)
        elif key == Qt.Key.Key_0 and ctrl:
            self._apply_scale(1.0)

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(build_menu_qss(self._tokens))

        act_copy = QAction("Копировать (Ctrl+C)", menu)
        act_copy.triggered.connect(self._copy_image)
        menu.addAction(act_copy)

        act_edit = QAction("Открыть в редакторе", menu)
        act_edit.triggered.connect(lambda: self.edit_requested.emit(self._image))
        menu.addAction(act_edit)

        act_ocr = QAction("Распознать текст (OCR)", menu)
        act_ocr.triggered.connect(lambda: self.ocr_requested.emit(self._image))
        menu.addAction(act_ocr)

        act_save = QAction("Сохранить как... (Ctrl+S)", menu)
        act_save.triggered.connect(lambda: self.save_requested.emit(self._image))
        menu.addAction(act_save)

        menu.addSeparator()

        act_reset = QAction("Сбросить масштаб и прозрачность", menu)
        act_reset.triggered.connect(self._reset_view)
        menu.addAction(act_reset)

        act_close = QAction("Закрыть (Esc)", menu)
        act_close.triggered.connect(self.close)
        menu.addAction(act_close)

        menu.exec(global_pos)

    def _reset_view(self) -> None:
        self._opacity = 1.0
        self.setWindowOpacity(1.0)
        self._apply_scale(1.0)
        self._show_hud("100%")

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        img_rect = self.rect().adjusted(2, 2, -2, -2)
        p.drawPixmap(img_rect, self._pixmap)

        # Crisp accent frame
        p.setPen(QPen(QColor(self._tokens.accent), 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0))

        if self._hud_text:
            font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
            p.setFont(font)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(self._hud_text) + 22
            th = fm.height() + 10
            rect = QRectF(
                (self.width() - tw) / 2,
                (self.height() - th) / 2,
                tw,
                th,
            )
            p.setPen(QPen(QColor(129, 140, 248, 180), 1))
            p.setBrush(QColor(15, 20, 32, 232))
            p.drawRoundedRect(rect, th / 2, th / 2)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._hud_text)

        p.end()

    def closeEvent(self, event) -> None:
        self.closed.emit(self)
        super().closeEvent(event)
