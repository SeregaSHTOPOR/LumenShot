"""Multi-monitor HiDPI screen & active window capture for Windows."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import List

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QPixmap


@dataclass
class DesktopSnapshot:
    pixmap: QPixmap
    virtual_rect: QRect
    dpr: float

    def crop_logical(self, logical_rect: QRect) -> QImage:
        """Crop a logical-coordinate rectangle relative to the overlay widget at full native resolution."""
        if logical_rect.isEmpty():
            return QImage()

        x = max(0, int(round(logical_rect.x() * self.dpr)))
        y = max(0, int(round(logical_rect.y() * self.dpr)))
        w = max(1, int(round(logical_rect.width() * self.dpr)))
        h = max(1, int(round(logical_rect.height() * self.dpr)))

        full_img = self.pixmap.toImage()
        clamped = QRect(x, y, w, h).intersected(full_img.rect())
        if clamped.isEmpty():
            return QImage()
        return full_img.copy(clamped)


def capture_virtual_desktop() -> DesktopSnapshot:
    """Capture all connected displays into a single HiDPI QPixmap aligned to Qt logical coordinates."""
    screens = QGuiApplication.screens()
    if not screens:
        return DesktopSnapshot(QPixmap(), QRect(), 1.0)

    virtual_rect = QRect()
    max_dpr = 1.0
    for screen in screens:
        virtual_rect = virtual_rect.united(screen.geometry())
        max_dpr = max(max_dpr, float(screen.devicePixelRatio()))

    phys_w = max(1, int(round(virtual_rect.width() * max_dpr)))
    phys_h = max(1, int(round(virtual_rect.height() * max_dpr)))

    canvas = QPixmap(QSize(phys_w, phys_h))
    canvas.setDevicePixelRatio(max_dpr)
    canvas.fill(Qt.GlobalColor.black)

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    for screen in screens:
        geom = screen.geometry()
        grab = screen.grabWindow(0)
        if not grab.isNull():
            target = QRect(geom.topLeft() - virtual_rect.topLeft(), geom.size())
            painter.drawPixmap(target, grab)

    painter.end()
    return DesktopSnapshot(pixmap=canvas, virtual_rect=virtual_rect, dpr=max_dpr)


def capture_active_window() -> QImage:
    """Capture the currently focused foreground window using DWM extended frame bounds."""
    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        snap = capture_virtual_desktop()
        return snap.pixmap.toImage()

    rect = wintypes.RECT()
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    res = dwmapi.DwmGetWindowAttribute(
        wintypes.HWND(hwnd),
        wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
        ctypes.byref(rect),
        ctypes.sizeof(rect),
    )
    if res != 0:
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))

    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        snap = capture_virtual_desktop()
        return snap.pixmap.toImage()

    # Grab via screen containing the window center
    center_phys_x = (rect.left + rect.right) // 2
    center_phys_y = (rect.top + rect.bottom) // 2

    screens = QGuiApplication.screens()
    target_screen = QGuiApplication.primaryScreen()
    for s in screens:
        g = s.geometry()
        dpr = s.devicePixelRatio()
        px_rect = QRect(
            int(round(g.x() * dpr)),
            int(round(g.y() * dpr)),
            int(round(g.width() * dpr)),
            int(round(g.height() * dpr)),
        )
        if px_rect.contains(QPoint(center_phys_x, center_phys_y)):
            target_screen = s
            break

    if target_screen is None:
        return QImage()

    dpr = target_screen.devicePixelRatio()
    g = target_screen.geometry()
    screen_grab = target_screen.grabWindow(0).toImage()

    # Convert physical window rect to coordinates inside this screen's grab image
    screen_phys_x = int(round(g.x() * dpr))
    screen_phys_y = int(round(g.y() * dpr))
    crop = QRect(
        rect.left - screen_phys_x,
        rect.top - screen_phys_y,
        width,
        height,
    ).intersected(screen_grab.rect())

    if crop.isEmpty():
        return screen_grab
    return screen_grab.copy(crop)


def enumerate_visible_windows(virtual_rect: QRect) -> List[QRect]:
    """Enumerate visible top-level windows in z-order, mapped to overlay logical coordinates.

    Called ONCE when the capture overlay opens (zero idle cost).
    """
    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi

    GWL_EXSTYLE = -20
    WS_EX_TOOLWINDOW = 0x00000080
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    DWMWA_CLOAKED = 14

    screens = QGuiApplication.screens()
    screen_infos = []
    for s in screens:
        g = s.geometry()
        dpr = float(s.devicePixelRatio())
        phys = QRect(
            int(round(g.x() * dpr)),
            int(round(g.y() * dpr)),
            int(round(g.width() * dpr)),
            int(round(g.height() * dpr)),
        )
        screen_infos.append((g, dpr, phys))

    results: List[QRect] = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if ex_style & WS_EX_TOOLWINDOW:
                return True

            # Skip cloaked (hidden UWP/virtual-desktop) windows
            cloaked = wintypes.DWORD(0)
            if (
                dwmapi.DwmGetWindowAttribute(
                    wintypes.HWND(hwnd),
                    wintypes.DWORD(DWMWA_CLOAKED),
                    ctypes.byref(cloaked),
                    ctypes.sizeof(cloaked),
                )
                == 0
                and cloaked.value != 0
            ):
                return True

            rect = wintypes.RECT()
            res = dwmapi.DwmGetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
                ctypes.byref(rect),
                ctypes.sizeof(rect),
            )
            if res != 0:
                user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))

            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w < 40 or h < 40:
                return True

            # Determine screen DPR containing window center
            cx = (rect.left + rect.right) // 2
            cy = (rect.top + rect.bottom) // 2
            dpr = 1.0
            for _g, s_dpr, phys in screen_infos:
                if phys.contains(QPoint(cx, cy)):
                    dpr = s_dpr
                    break
            else:
                if screen_infos:
                    dpr = screen_infos[0][1]

            log_x = int(round(rect.left / dpr)) - virtual_rect.x()
            log_y = int(round(rect.top / dpr)) - virtual_rect.y()
            log_w = int(round(w / dpr))
            log_h = int(round(h / dpr))

            overlay_bounds = QRect(0, 0, virtual_rect.width(), virtual_rect.height())
            clamped = QRect(log_x, log_y, log_w, log_h).intersected(overlay_bounds)
            if clamped.width() >= 30 and clamped.height() >= 30:
                results.append(clamped)
        except Exception:
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(_callback), 0)
    return results
