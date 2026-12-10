"""Lightweight Scrolling Screenshot Capture using DPI-safe Win32 wheel scroll + Pillow stitching.

Zero idle overhead: imported only when Scrolling Capture is triggered, stops immediately on
bottom detection or Stop button, and frees all intermediate frames right after stitching.
"""

from __future__ import annotations

import ctypes
import io
from ctypes import Structure, Union, c_long, c_uint32, c_ulong, c_ushort, sizeof, wintypes
from typing import List, Optional, Tuple

from PySide6.QtCore import QBuffer, QIODevice, QObject, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .theme import ThemeTokens, build_toolbar_qss


def _exclude_from_capture(hwnd: int) -> None:
    try:
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        ctypes.windll.user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), WDA_EXCLUDEFROMCAPTURE)
    except Exception:
        pass


class _MOUSEINPUT(Structure):
    _fields_ = [
        ("dx", c_long),
        ("dy", c_long),
        ("mouseData", c_uint32),
        ("dwFlags", c_uint32),
        ("time", c_uint32),
        ("dwExtraInfo", ctypes.POINTER(c_ulong)),
    ]


class _INPUT_UNION(Union):
    _fields_ = [("mi", _MOUSEINPUT)]


class _INPUT(Structure):
    _fields_ = [("type", c_uint32), ("union", _INPUT_UNION)]


def _send_mouse_wheel_down(logical_pos: QPoint, notches: int = 4) -> None:
    """Move cursor using DPI-aware Qt positioning and emit a native Win32 wheel scroll."""
    # QCursor.setPos automatically converts Qt logical coordinates to physical multi-monitor pixels!
    QCursor.setPos(logical_pos)
    INPUT_MOUSE = 0
    MOUSEEVENTF_WHEEL = 0x0800
    WHEEL_DELTA = 120
    delta = (-WHEEL_DELTA * notches) & 0xFFFFFFFF

    inp = _INPUT()
    inp.type = INPUT_MOUSE
    inp.union.mi = _MOUSEINPUT(0, 0, delta, MOUSEEVENTF_WHEEL, 0, None)
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), sizeof(_INPUT))


def _frames_are_same(img_a, img_b) -> bool:
    """Fast tolerance-based equality check (ignores blinking cursors & scrollbar jitter)."""
    w, h = img_a.size
    if img_b.size != (w, h) or w < 8 or h < 8:
        return False
    # Exclude rightmost 8% (scrollbar)
    crop_w = max(8, int(w * 0.92))
    a = img_a.crop((0, 0, crop_w, h)).convert("L").resize((64, 64)).tobytes()
    b = img_b.crop((0, 0, crop_w, h)).convert("L").resize((64, 64)).tobytes()
    avg_diff = sum(abs(x - y) for x, y in zip(a, b)) / (64 * 64)
    return avg_diff < 1.2


def _detect_static_margins(prev_rows: List[bytes], curr_rows: List[bytes]) -> Tuple[int, int]:
    """Detect sticky header height (top) and sticky footer height (bottom) shared identically."""
    h = min(len(prev_rows), len(curr_rows))
    max_header = h // 3
    max_footer = h // 4

    header = 0
    while header < max_header:
        r1 = prev_rows[header]
        r2 = curr_rows[header]
        if sum(abs(a - b) for a, b in zip(r1, r2)) / len(r1) < 2.0:
            header += 1
        else:
            break

    footer = 0
    while footer < max_footer:
        r1 = prev_rows[h - 1 - footer]
        r2 = curr_rows[h - 1 - footer]
        if sum(abs(a - b) for a, b in zip(r1, r2)) / len(r1) < 2.0:
            footer += 1
        else:
            break

    return header, footer


def _find_scroll_shift(prev_img, curr_img) -> Tuple[int, int, int]:
    """Find how many pixels curr_img scrolled down relative to prev_img.

    Returns (scroll_dy, sticky_header, sticky_footer).
    scroll_dy == 0 means no reliable scroll movement was found.
    """
    w, h = prev_img.size
    if curr_img.size != (w, h) or w < 16 or h < 32:
        return 0, 0, 0

    # Strip rightmost 20px (or 6%) to ignore vertical scrollbars during alignment
    crop_w = max(16, w - max(18, int(w * 0.06)))
    sample_w = 96

    s_prev = prev_img.crop((0, 0, crop_w, h)).convert("L").resize((sample_w, h))
    s_curr = curr_img.crop((0, 0, crop_w, h)).convert("L").resize((sample_w, h))
    pb = s_prev.tobytes()
    cb = s_curr.tobytes()

    prev_rows = [pb[y * sample_w : (y + 1) * sample_w] for y in range(h)]
    curr_rows = [cb[y * sample_w : (y + 1) * sample_w] for y in range(h)]

    header, footer = _detect_static_margins(prev_rows, curr_rows)
    usable_h = h - header - footer
    if usable_h < 24:
        return 0, header, footer

    # Pick a rich reference band near the top of the moving area in curr_img
    band = min(64, max(24, usable_h // 3))
    ref_y = header + min(8, max(0, usable_h - band - 4))
    ref_slice = cb[ref_y * sample_w : (ref_y + band) * sample_w]

    # Search for where ref_slice appeared in prev_img (must be lower than ref_y, i.e., dy > 0)
    max_dy = max(4, usable_h - band - 2)
    min_dy = 4

    def _score_dy(dy: int) -> float:
        py = ref_y + dy
        cand = pb[py * sample_w : (py + band) * sample_w]
        if len(cand) != len(ref_slice):
            return 999.0
        # Sample every 3rd byte for speed during coarse pass
        total = sum(abs(a - b) for a, b in zip(cand[::3], ref_slice[::3]))
        return total / max(1, len(ref_slice) // 3)

    # Coarse search (step 3px)
    best_dy = 0
    best_score = 999.0
    for dy in range(min_dy, max_dy + 1, 3):
        sc = _score_dy(dy)
        if sc < best_score:
            best_score = sc
            best_dy = dy

    # Fine 1px refinement around best_dy
    if best_dy > 0:
        lo = max(min_dy, best_dy - 4)
        hi = min(max_dy, best_dy + 4)
        for dy in range(lo, hi + 1):
            py = ref_y + dy
            cand = pb[py * sample_w : (py + band) * sample_w]
            if len(cand) != len(ref_slice):
                continue
            sc = sum(abs(a - b) for a, b in zip(cand, ref_slice)) / max(1, len(ref_slice))
            if sc < best_score:
                best_score = sc
                best_dy = dy

    if best_score < 14.0 and best_dy >= min_dy:
        return best_dy, header, footer
    return 0, header, footer


def stitch_pil_frames(png_frames: List[bytes]) -> QImage:
    """Stitch a sequence of vertical PNG frames into one seamless QImage."""
    from PIL import Image

    if not png_frames:
        return QImage()
    imgs = [Image.open(io.BytesIO(raw)).convert("RGB") for raw in png_frames]
    if len(imgs) == 1:
        return _pil_to_qimage(imgs[0])

    # Build a list of (image, crop_top, crop_bottom) strips, then compose once
    w, h = imgs[0].size
    strips: List[Tuple[object, int, int]] = []
    # Start with frame 0 (will trim its bottom sticky footer if subsequent frames share it)
    first_footer = 0
    last_footer = 0

    for idx in range(1, len(imgs)):
        prev_im = imgs[idx - 1]
        curr_im = imgs[idx]
        dy, header, footer = _find_scroll_shift(prev_im, curr_im)
        if dy <= 0:
            continue
        if not strips:
            first_footer = footer
            strips.append((imgs[0], 0, h - first_footer))
        # The newly revealed region in curr_im is the bottom `dy` rows above the sticky footer
        new_bottom = h - footer
        new_top = max(header, new_bottom - dy)
        if new_bottom > new_top:
            strips.append((curr_im, new_top, new_bottom))
            last_footer = footer

    if not strips:
        return _pil_to_qimage(imgs[0])

    # Re-append the sticky footer once at the very bottom if present
    if last_footer > 0:
        strips.append((imgs[-1], h - last_footer, h))

    total_h = sum(bot - top for _, top, bot in strips)
    # Cap extreme height to avoid OOM on infinite-scroll pages
    total_h = min(total_h, 24000)

    combined = Image.new("RGB", (w, total_h))
    y_cursor = 0
    for im, top, bot in strips:
        if y_cursor >= total_h:
            break
        strip_h = min(bot - top, total_h - y_cursor)
        if strip_h <= 0:
            continue
        part = im.crop((0, top, w, top + strip_h))
        combined.paste(part, (0, y_cursor))
        y_cursor += strip_h

    return _pil_to_qimage(combined)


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
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(region.adjusted(-3, -3, 3, 3))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        _exclude_from_capture(int(self.winId()))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(QPen(self._accent, 2.5, Qt.PenStyle.DashLine))
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()


class ScrollingCaptureController(QObject):
    """Auto-scrolls a selected region and stitches captured frames into one long screenshot."""

    finished_capture = Signal(QImage)
    cancelled = Signal()

    MAX_STEPS = 25

    def __init__(self, region_global: QRect, tokens: ThemeTokens, parent=None) -> None:
        super().__init__(parent)
        self._region = QRect(region_global)
        self._tokens = tokens
        self._frames: List[bytes] = []
        self._last_pil = None
        self._steps = 0
        self._active = False
        self._same_count = 0

        self._border = _ScrollBorder(self._region, tokens.accent)
        self._bar = self._build_bar()

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._step_scroll)

    def _build_bar(self) -> QFrame:
        bar = QFrame(None)
        bar.setObjectName("FloatingBar")
        bar.setStyleSheet(build_toolbar_qss(self._tokens))
        bar.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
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
        bx = self._region.center().x() - bar.width() // 2
        by = self._region.top() - bar.height() - 10
        screen = QGuiApplication.screenAt(self._region.center()) or QGuiApplication.primaryScreen()
        if screen:
            sg = screen.availableGeometry()
            if by < sg.top() + 8:
                by = self._region.bottom() + 10
            bx = max(sg.left() + 8, min(sg.right() - bar.width() - 8, bx))
            by = max(sg.top() + 8, min(sg.bottom() - bar.height() - 8, by))
        bar.move(bx, by)
        return bar

    def start(self) -> None:
        self._active = True
        self._border.show()
        self._bar.show()
        # Wait briefly so CaptureOverlay is fully closed before capturing frame 1
        QTimer.singleShot(220, self._begin_first_frame)

    def _begin_first_frame(self) -> None:
        if not self._active:
            return
        self._capture_current()
        self._timer.start(220)

    def _capture_current(self) -> bool:
        from PIL import Image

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

        cur_pil = Image.open(io.BytesIO(raw)).convert("RGB")
        if self._last_pil is not None and _frames_are_same(self._last_pil, cur_pil):
            return False

        self._last_pil = cur_pil
        self._frames.append(raw)
        self._lbl.setText(f"Прокрутка: кадров {len(self._frames)}")
        return True

    def _step_scroll(self) -> None:
        if not self._active:
            return
        self._steps += 1
        if self._steps >= self.MAX_STEPS:
            self.finish()
            return
        # Move cursor to center of selected region (DPI-safe) and scroll down
        _send_mouse_wheel_down(self._region.center(), notches=4)
        # Wait ~320ms so smooth scrolling in Chrome/Edge/apps finishes settling
        QTimer.singleShot(320, self._after_scroll)

    def _after_scroll(self) -> None:
        if not self._active:
            return
        changed = self._capture_current()
        if not changed:
            self._same_count += 1
            if self._same_count >= 2:
                self.finish()
                return
        else:
            self._same_count = 0
        self._timer.start(140)

    def finish(self) -> None:
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self._border.close()
        self._bar.close()
        frames = self._frames
        self._frames = []
        self._last_pil = None
        img = stitch_pil_frames(frames) if frames else QImage()
        self.finished_capture.emit(img)

    def cancel(self) -> None:
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self._frames.clear()
        self._last_pil = None
        self._border.close()
        self._bar.close()
        self.cancelled.emit()
