"""Studio Beautify renderer: rounded corners, elevation shadow, and curated gradients."""

from __future__ import annotations

from typing import Dict, List, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

# Each preset: (display_name, [stop0, stop0.5, stop1])
BEAUTIFY_PRESETS: Dict[str, Tuple[str, List[str]]] = {
    "indigo": ("Индиго", ["#6366F1", "#8B5CF6", "#EC4899"]),
    "ocean": ("Океан", ["#06B6D4", "#3B82F6", "#6366F1"]),
    "sunset": ("Закат", ["#F59E0B", "#F43F5E", "#A855F7"]),
    "emerald": ("Изумруд", ["#0D9488", "#10B981", "#3B82F6"]),
    "midnight": ("Полночь", ["#0F172A", "#1E293B", "#312E81"]),
    "pearl": ("Жемчуг", ["#E2E8F0", "#C7D2FE", "#FBCFE8"]),
}


def apply_beautify(
    image: QImage,
    preset_key: str = "indigo",
    padding: int = 44,
    corner_radius: int = 14,
    shadow_strength: int = 75,
) -> QImage:
    """Wrap a screenshot in a studio-grade gradient background with rounded corners and soft shadow."""
    if image.isNull():
        return image

    w = image.width()
    h = image.height()

    pad = max(8, min(140, int(padding)))
    radius = max(0, min(40, int(corner_radius)))
    shadow_k = max(0.0, min(1.0, float(shadow_strength) / 100.0))

    out_w = w + pad * 2
    out_h = h + pad * 2

    out = QImage(out_w, out_h, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)

    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    # 1. Diagonal gradient background
    _, stops = BEAUTIFY_PRESETS.get(preset_key, BEAUTIFY_PRESETS["indigo"])
    grad = QLinearGradient(QPointF(0, 0), QPointF(out_w, out_h))
    grad.setColorAt(0.0, QColor(stops[0]))
    grad.setColorAt(0.5, QColor(stops[1]))
    grad.setColorAt(1.0, QColor(stops[2]))
    p.fillRect(QRectF(0, 0, out_w, out_h), QBrush(grad))

    # Subtle ambient radial glow in top-left for studio depth
    glow = QRadialGradient(QPointF(out_w * 0.2, out_h * 0.15), max(out_w, out_h) * 0.75)
    glow.setColorAt(0.0, QColor(255, 255, 255, 45))
    glow.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(0, 0, out_w, out_h), QBrush(glow))

    card_rect = QRectF(pad, pad, w, h)

    # 2. Soft multi-layered drop shadow under the screenshot card
    if shadow_k > 0.01:
        shadow_layers = [
            (0, 18, 22, 22),
            (0, 14, 16, 26),
            (0, 10, 11, 32),
            (0, 6, 7, 40),
            (0, 3, 3, 50),
        ]
        p.setPen(Qt.PenStyle.NoPen)
        for ox, oy, spread, base_alpha in shadow_layers:
            alpha = max(1, min(255, int(round(base_alpha * shadow_k))))
            s_rect = card_rect.adjusted(-spread, -spread + oy, spread, spread + oy)
            p.setBrush(QColor(10, 12, 24, alpha))
            p.drawRoundedRect(s_rect, radius + spread * 0.45, radius + spread * 0.45)

    # 3. Rounded screenshot image
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(card_rect, radius, radius)
    p.setClipPath(clip)
    p.drawImage(card_rect, image)
    p.restore()

    # 4. Crisp subtle glass rim border
    p.setPen(QPen(QColor(255, 255, 255, 55), 1.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(card_rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

    p.end()
    return out
