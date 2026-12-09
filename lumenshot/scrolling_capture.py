"""Lightweight Scrolling Screenshot Capture using Win32 wheel scroll + Pillow overlap stitching.

Zero idle overhead: imported only when Scrolling Capture is triggered, stops immediately on
bottom detection or Stop button, and frees all intermediate frames right after stitching.
"""

from __future__ import annotations

import ctypes
import io
from typing import List, Optional

from PySide6.QtCore import QBuffer, QIODevice, QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .theme import ThemeTokens, build_toolbar_qss


def _send_mouse_wheel_down(global_x: int, global_y: int, notches: int = 3) -> None:
    user32 = ctypes.windll.user32
    user32.SetCursorPos(int(global_x), int(global_y))
    MOUSEEVENTF_WHEEL = 0x0800
    WHEEL_DELTA = 120
    user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, -WHEEL_DELTA * notches, 0)


def _find_vertical_overlap(top_img, bot_img) -> int:
    """Find how many top rows of bot_img overlap the bottom of top_img using fast row sampling."""
    w, h1 = top_img.size
    _, h2 = bot_img.size
    if w < 10 or h1 < 20 or h2 < 20:
        return 0

    # Downscale width to 64px grayscale for ultra-fast, noise-tolerant row comparison
    s_top = top_img.convert("L").resize((64, h1))
    s_bot = bot_img.convert("L").resize((64, h2))
    top_bytes = s_top.tobytes()
    bot_bytes = s_bot.tobytes()

    band = min(24, h2 // 3)
    ref_band = bot_bytes[: band * 64]

    max_search = min(h1 - band, h2 - band)
    best_overlap = 0
    best_score = 999999

    for y in range(max(0, h1 - h2), h1 - band, 2):
        cand = top_bytes[y * 64 : (y + band) * 64]
        diff = sum(abs(a - b) for a, b in zip(cand[::4], ref_band[::4]))
        if diff < best_score:
            best_score = diff
            best_overlap = h1 - y

    # Accept match only if average per-pixel difference is small
    avg_diff = best_score / max(1, (band * 16))
    return best_overlap if avg_diff < 12.0 else 0


def stitch_pil_frames(png_frames: List[bytes]) -> QImage:
    """Stitch a sequence of vertical PNG frames into one seamless QImage."""
    from PIL import Image

    if not png_frames:
        return QImage()
    imgs = [Image.open(io.BytesIO(raw)).convert("RGB") for raw in png_frames]
    if len(imgs) == 1:
        return _pil_to_qimage(imgs[0])

    stitched = imgs[0]
    for nxt in imgs[1:]:
        overlap = _find_vertical_overlap(stitched, nxt)
        if overlap >= nxt.height - 4:
            continue
        new_part = nxt.crop((0, overlap, nxt.width, nxt.height))
        combined = Image.new("RGB", (stitched.width, stitched.height + new_part.height))
        combined.paste(stitched, (0, 0))
        combined.paste(new_part, (0, stitched.height))
        stitched = combined

    return _pil_to_qimage(stitched)


def _pil_to_qimage(pil_img) -> QImage:
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    qimg = QImage()
    qimg.loadFromData(buf.getvalue(), "PNG")
    return qimg


class _ScrollBorder(QWidget):
    def __init__(self, region: QRect, accent: str) -> None:
        super().__init__(None)
        self._accent = QColor(accent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(region.adjusted(-3, -3, 3, 3))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(QPen(self._accent, 2.5, Qt.PenStyle.DashLine))
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()


class ScrollingCaptureController(QObject):
    """Auto-scrolls a selected region and stitches captured frames into one long screenshot."""

    finished_capture = Signal(QImage)
    cancelled = Signal()

    MAX_STEPS = 18

    def __init__(self, region_global: QRect, tokens: ThemeTokens, parent=None) -> None:
        super().__init__(parent)
        self._region = QRect(region_global)
        self._tokens = tokens
        self._frames: List[bytes] = []
        self._last_frame_bytes: Optional[bytes] = None
        self._steps = 0

        self._border = _ScrollBorder(self._region, tokens.accent)
        self._bar = self._build_bar()

        self._timer = QTimer(self)
        self._timer.setInterval(380)
        self._timer.timeout.connect(self._tick)

    def _build_bar(self) -> QFrame:
        bar = QFrame(None)
        bar.setObjectName("FloatingBar")
        bar.setStyleSheet(build_toolbar_qss(self._tokens))
        bar.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        bar.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(8)

        self._lbl = QLabel("Прокрутка: кадр 1...", bar)
        self._lbl.setStyleSheet(f"color: {self._tokens.text}; font-weight: 600; font-size: 12px;")
        lay.addWidget(self._lbl)

        stop_btn = QPushButton("Готово", bar)
        stop_btn.setObjectName("PrimaryAction")
        stop_btn.setFixedHeight(26)
        stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        stop_btn.clicked.connect(self.finish)
        lay.addWidget(stop_btn)

        cancel_btn = QPushButton("✕", bar)
        cancel_btn.setFixedSize(26, 26)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.cancel)
        lay.addWidget(cancel_btn)

        bar.adjustSize()
        bar.move(self._region.center().x() - bar.width() // 2, max(12, self._region.top() - bar.height() - 10))
        return bar

    def start(self) -> None:
        self._border.show()
        self._bar.show()
        self._capture_current()
        self._timer.start()

    def _capture_current(self) -> bool:
        screen = QGuiApplication.screenAt(self._region.center()) or QGuiApplication.primaryScreen()
        if screen is None:
            return False
        sg = screen.geometry()
        pm = screen.grabWindow(
            0,
            self._region.x() - sg.x(),
            self._region.y() - sg.y(),
            self._region.width(),
            self._region.height(),
        )
        if pm.isNull():
            return False
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pm.toImage().save(buf, "PNG")
        raw = bytes(buf.data())
        buf.close()

        if self._last_frame_bytes is not None and raw == self._last_frame_bytes:
            return False
        self._last_frame_bytes = raw
        self._frames.append(raw)
        self._lbl.setText(f"Прокрутка: кадров {len(self._frames)}")
        return True

    def _tick(self) -> None:
        self._steps += 1
        if self._steps >= self.MAX_STEPS:
            self.finish()
            return
        center = self._region.center()
        _send_mouse_wheel_down(center.x(), center.y(), notches=4)
        QTimer.singleShot(180, self._after_scroll)

    def _after_scroll(self) -> None:
        if not self._timer.isActive():
            return
        changed = self._capture_current()
        if not changed:
            self.finish()

    def finish(self) -> None:
        self._timer.stop()
        self._border.close()
        self._bar.close()
        frames = self._frames
        self._frames = []
        img = stitch_pil_frames(frames) if frames else QImage()
        self.finished_capture.emit(img)

    def cancel(self) -> None:
        self._timer.stop()
        self._frames.clear()
        self._border.close()
        self._bar.close()
        self.cancelled.emit()
