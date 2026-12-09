"""Lightweight text watermark renderer for exported screenshots."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter


def apply_watermark(
    image: QImage,
    text: str,
    position: str = "bottom-right",
    opacity: int = 45,
) -> QImage:
    """Stamp a crisp semi-transparent watermark onto a copy of image."""
    if image.isNull() or not text or not text.strip():
        return image

    out = image.copy()
    w, h = out.width(), out.height()
    alpha = max(15, min(255, int(round(255 * (max(10, min(100, opacity)) / 100.0)))))

    font_size = max(12, min(42, int(round(min(w, h) * 0.038))))
    font = QFont("Segoe UI", font_size, QFont.Weight.DemiBold)

    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.setFont(font)

    fm = QFontMetricsF(font)
    tw = fm.horizontalAdvance(text)
    th = fm.height()
    pad = max(14.0, font_size * 0.85)

    if position == "top-left":
        rect = QRectF(pad, pad, tw + 8, th + 4)
    elif position == "top-right":
        rect = QRectF(w - tw - pad - 8, pad, tw + 8, th + 4)
    elif position == "bottom-left":
        rect = QRectF(pad, h - th - pad - 4, tw + 8, th + 4)
    elif position == "center":
        rect = QRectF((w - tw - 8) / 2.0, (h - th - 4) / 2.0, tw + 8, th + 4)
    else:  # bottom-right
        rect = QRectF(w - tw - pad - 8, h - th - pad - 4, tw + 8, th + 4)

    # Subtle dark shadow for legibility on light backgrounds
    p.setPen(QColor(0, 0, 0, min(200, int(alpha * 0.85))))
    p.drawText(rect.translated(QPointF(1.5, 1.5)), Qt.AlignmentFlag.AlignCenter, text)

    p.setPen(QColor(255, 255, 255, alpha))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return out
