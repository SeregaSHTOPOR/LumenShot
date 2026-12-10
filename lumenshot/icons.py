"""Style-transformed vector icon engine for LumenShot.

Every single style renders genuinely distinct iconography (not just recolored outlines):
- modern    : Clean thin-line Fluent geometric vector glyphs
- glass     : Liquid Glass (macOS/iOS 26) luminous frosted glass droplets + specular crescent
- skeuo     : Skeuomorphism — 3D shaded physical objects (wooden pencil, metal pin, floppy disk, bevels)
- cyberpunk : Tactical Night-City HUD glyphs with RGB chromatic split, sharp miter cuts & neon brackets
- steampunk : Victorian brass & clockwork icons with copper gears, rivets, quill nib & antique gold bevels
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)


def _draw_gear(p: QPainter, center: QPointF, outer_r: float, inner_r: float, teeth: int = 8) -> None:
    path = QPainterPath()
    step = (2.0 * math.pi) / teeth
    for i in range(teeth):
        a0 = i * step
        a1 = a0 + step * 0.22
        a2 = a0 + step * 0.45
        a3 = a0 + step * 0.72
        pts = [
            QPointF(center.x() + math.cos(a0) * inner_r, center.y() + math.sin(a0) * inner_r),
            QPointF(center.x() + math.cos(a1) * outer_r, center.y() + math.sin(a1) * outer_r),
            QPointF(center.x() + math.cos(a2) * outer_r, center.y() + math.sin(a2) * outer_r),
            QPointF(center.x() + math.cos(a3) * inner_r, center.y() + math.sin(a3) * inner_r),
        ]
        if i == 0:
            path.moveTo(pts[0])
        else:
            path.lineTo(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
    path.closeSubpath()
    p.drawPath(path)


def create_app_pixmap(size: int = 64, style: str = "modern", accent: str = "#6366F1") -> QPixmap:
    """Create a completely bespoke app emblem for each of the 5 visual worlds."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    pad = size * 0.06
    rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    acc = QColor(accent) if QColor(accent).isValid() else QColor("#6366F1")
    cx, cy = size / 2.0, size / 2.0

    if style == "steampunk":
        # Victorian burnished brass clockwork cogwheel + riveted glass ocular lens
        brass = QLinearGradient(rect.topLeft(), rect.bottomRight())
        brass.setColorAt(0.0, QColor("#FCE3A6"))
        brass.setColorAt(0.42, QColor("#C6832B"))
        brass.setColorAt(1.0, QColor("#5A300A"))
        p.setPen(QPen(QColor("#3D1F05"), max(1.0, size * 0.025)))
        p.setBrush(QBrush(brass))
        _draw_gear(p, QPointF(cx, cy), size * 0.46, size * 0.37, teeth=10)

        # Recessed dark leather ring + brass bezel
        p.setBrush(QColor("#1B120C"))
        p.setPen(QPen(QColor("#E5B45C"), max(1.5, size * 0.045)))
        p.drawEllipse(QPointF(cx, cy), size * 0.31, size * 0.31)

        # 4 copper rivets on inner bezel
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FCE3A6"))
        for i in range(4):
            a = i * math.pi / 2.0 + math.pi / 4.0
            p.drawEllipse(
                QPointF(cx + math.cos(a) * size * 0.27, cy + math.sin(a) * size * 0.27),
                max(1.2, size * 0.03),
                max(1.2, size * 0.03),
            )

        # Glowing warm amber/accent iris
        iris = QRadialGradient(QPointF(cx - size * 0.04, cy - size * 0.04), size * 0.20)
        iris.setColorAt(0.0, QColor("#FFF7DC"))
        iris.setColorAt(0.45, acc)
        iris.setColorAt(1.0, QColor("#3D1E06"))
        p.setBrush(QBrush(iris))
        p.drawEllipse(QPointF(cx, cy), size * 0.18, size * 0.18)
        p.end()
        return pm

    if style == "cyberpunk":
        # Sharp chamfered obsidian HUD plate + electric yellow & neon chromatic crosshair
        cut = size * 0.23
        path = QPainterPath()
        path.moveTo(pad + cut, pad)
        path.lineTo(size - pad - cut, pad)
        path.lineTo(size - pad, pad + cut)
        path.lineTo(size - pad, size - pad - cut)
        path.lineTo(size - pad - cut, size - pad)
        path.lineTo(pad + cut, size - pad)
        path.lineTo(pad, size - pad - cut)
        path.lineTo(pad, pad + cut)
        path.closeSubpath()

        p.setBrush(QColor("#060813"))
        p.setPen(QPen(acc, max(2.0, size * 0.065)))
        p.drawPath(path)

        # Yellow top tactical bar
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FCEE0A"))
        p.drawRect(QRectF(cx - size * 0.18, pad + size * 0.05, size * 0.36, max(2.0, size * 0.055)))

        # Chromatic magenta ghost + cyan HUD crosshair
        m = size * 0.26
        p.setPen(QPen(QColor("#FF0055"), max(1.5, size * 0.045)))
        p.drawLine(QPointF(m + 1.5, cy + 1.0), QPointF(size - m + 1.5, cy + 1.0))
        p.drawLine(QPointF(cx + 1.5, m + 1.0), QPointF(cx + 1.5, size - m + 1.0))

        p.setPen(QPen(QColor("#00F0FF"), max(1.5, size * 0.045)))
        p.drawLine(QPointF(m, cy), QPointF(size - m, cy))
        p.drawLine(QPointF(cx, m), QPointF(cx, size - m))

        p.setPen(QPen(QColor("#FCEE0A"), max(1.5, size * 0.045)))
        p.setBrush(QColor("#060813"))
        p.drawRect(QRectF(cx - size * 0.11, cy - size * 0.11, size * 0.22, size * 0.22))
        p.end()
        return pm

    if style == "skeuo":
        # Tactile physical Leica-style brushed aluminum & dark leather camera body!
        radius = size * 0.22
        body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        body.setColorAt(0.0, QColor("#D0D7E2"))
        body.setColorAt(0.28, QColor("#7E8796"))
        body.setColorAt(0.32, QColor("#2B2F37"))
        body.setColorAt(0.92, QColor("#1D2027"))
        body.setColorAt(1.0, QColor("#4A515E"))
        p.setPen(QPen(QColor("#E2E8F0"), max(1.2, size * 0.035)))
        p.setBrush(QBrush(body))
        p.drawRoundedRect(rect, radius, radius)

        # Chrome bezel ring
        bezel = QLinearGradient(QPointF(cx, cy - size * 0.28), QPointF(cx, cy + size * 0.28))
        bezel.setColorAt(0.0, QColor("#F8FAFC"))
        bezel.setColorAt(0.5, QColor("#64748B"))
        bezel.setColorAt(1.0, QColor("#1E293B"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bezel))
        p.drawEllipse(QPointF(cx, cy + size * 0.04), size * 0.27, size * 0.27)

        # Deep optical glass camera lens
        lens = QRadialGradient(QPointF(cx - size * 0.05, cy - size * 0.02), size * 0.22)
        lens.setColorAt(0.0, acc.lighter(135))
        lens.setColorAt(0.45, QColor("#0B162C"))
        lens.setColorAt(1.0, QColor("#020617"))
        p.setBrush(QBrush(lens))
        p.drawEllipse(QPointF(cx, cy + size * 0.04), size * 0.21, size * 0.21)

        # Glossy curved optical specular glint
        p.setBrush(QColor(255, 255, 255, 210))
        p.drawEllipse(QPointF(cx - size * 0.07, cy - size * 0.04), size * 0.06, size * 0.045)
        # Red shutter indicator dot top-right
        p.setBrush(QColor("#EF4444"))
        p.drawEllipse(QPointF(size - pad - size * 0.14, pad + size * 0.12), size * 0.045, size * 0.045)
        p.end()
        return pm

    if style == "glass":
        # macOS/iOS 26 Liquid Glass translucent prismatic droplet squircle
        radius = size * 0.30
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, QColor(min(255, acc.red() + 65), min(255, acc.green() + 65), min(255, acc.blue() + 65), 185))
        grad.setColorAt(0.5, QColor(acc.red(), acc.green(), acc.blue(), 205))
        grad.setColorAt(1.0, QColor(acc.darker(155).red(), acc.darker(155).green(), acc.darker(155).blue(), 225))
        p.setPen(QPen(QColor(255, 255, 255, 220), max(1.6, size * 0.045)))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(rect, radius, radius)

        # Strong liquid-glass curved top caustic reflection
        sheen = QLinearGradient(QPointF(cx, pad), QPointF(cx, cy + size * 0.04))
        sheen.setColorAt(0.0, QColor(255, 255, 255, 165))
        sheen.setColorAt(0.55, QColor(255, 255, 255, 42))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(sheen))
        p.drawRoundedRect(QRectF(pad + size * 0.08, pad + size * 0.04, size - 2 * pad - size * 0.16, size * 0.42), size * 0.22, size * 0.22)
    else:
        # Modern Dark default
        radius = size * 0.24
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, acc)
        grad.setColorAt(0.6, acc.darker(115))
        grad.setColorAt(1.0, QColor("#EC4899"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(rect, radius, radius)

        highlight = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.center().y()))
        highlight.setColorAt(0.0, QColor(255, 255, 255, 65))
        highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(highlight))
        p.drawRoundedRect(rect, radius, radius)

    # Viewfinder corner brackets (white) for modern & glass
    pen_w = max(2.0, size * 0.085)
    pen = QPen(QColor("#FFFFFF"), pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    m = size * 0.25
    b = size * 0.16
    p.drawLine(QPointF(m, m + b), QPointF(m, m))
    p.drawLine(QPointF(m, m), QPointF(m + b, m))
    p.drawLine(QPointF(size - m - b, m), QPointF(size - m, m))
    p.drawLine(QPointF(size - m, m), QPointF(size - m, m + b))
    p.drawLine(QPointF(m, size - m - b), QPointF(m, size - m))
    p.drawLine(QPointF(m, size - m), QPointF(m + b, size - m))
    p.drawLine(QPointF(size - m - b, size - m), QPointF(size - m, size - m))
    p.drawLine(QPointF(size - m, size - m - b), QPointF(size - m, size - m))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    dot_r = size * 0.105
    p.drawEllipse(QPointF(cx, cy), dot_r, dot_r)

    p.end()
    return pm


def create_app_icon(style: str = "modern", accent: str = "#6366F1") -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_app_pixmap(sz, style=style, accent=accent))
    return icon


def export_ico_file(output_path: Path) -> None:
    """Save a crisp Windows .ico file for PyInstaller packaging."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pm = create_app_pixmap(256)
    pm.save(str(output_path), "ICO")


def _draw_skeuo_physical_icon(p: QPainter, name: str, acc: QColor) -> bool:
    """Draw miniature 3D shaded physical objects for Skeuomorphism style."""
    if name == "pen":
        # Real yellow wooden pencil with pink eraser & sharpened tip!
        p.save()
        p.translate(10.0, 10.0)
        p.rotate(-45)
        # Yellow wood shaft
        shaft = QLinearGradient(QPointF(0, -2.6), QPointF(0, 2.6))
        shaft.setColorAt(0.0, QColor("#FDE047"))
        shaft.setColorAt(0.55, QColor("#EAB308"))
        shaft.setColorAt(1.0, QColor("#A16207"))
        p.setPen(QPen(QColor("#422006"), 0.7))
        p.setBrush(QBrush(shaft))
        p.drawRect(QRectF(-4.5, -2.4, 8.5, 4.8))
        # Metal ferrule + pink eraser
        p.setBrush(QColor("#CBD5E1"))
        p.drawRect(QRectF(4.0, -2.4, 1.8, 4.8))
        p.setBrush(QColor("#F472B6"))
        p.drawRoundedRect(QRectF(5.6, -2.3, 2.5, 4.6), 1.0, 1.0)
        # Sharpened wood cone + graphite tip
        cone = QPolygonF([QPointF(-4.5, -2.4), QPointF(-8.2, 0.0), QPointF(-4.5, 2.4)])
        p.setBrush(QColor("#F5D0A9"))
        p.drawPolygon(cone)
        tip = QPolygonF([QPointF(-6.8, -0.9), QPointF(-8.4, 0.0), QPointF(-6.8, 0.9)])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1E293B"))
        p.drawPolygon(tip)
        p.restore()
        return True

    if name == "save":
        # Classic 3D blue/slate physical floppy disk!
        p.setPen(QPen(QColor("#0F172A"), 0.9))
        dg = QLinearGradient(QPointF(0, 3), QPointF(0, 17))
        dg.setColorAt(0.0, QColor("#3B82F6"))
        dg.setColorAt(1.0, QColor("#1D4ED8"))
        p.setBrush(QBrush(dg))
        p.drawRoundedRect(QRectF(3.2, 3.2, 13.6, 13.6), 1.6, 1.6)
        # Chrome shutter top
        p.setBrush(QColor("#E2E8F0"))
        p.drawRect(QRectF(6.2, 3.2, 7.2, 4.6))
        p.setBrush(QColor("#1E293B"))
        p.drawRect(QRectF(10.6, 4.2, 1.6, 2.8))
        # White paper label bottom
        p.setBrush(QColor("#F8FAFC"))
        p.drawRect(QRectF(5.2, 10.6, 9.6, 6.2))
        p.setPen(QPen(QColor("#EF4444"), 0.9))
        p.drawLine(QPointF(6.4, 12.6), QPointF(13.6, 12.6))
        return True

    if name == "pin":
        # Real glossy red pushpin with steel needle
        p.setPen(QPen(QColor("#CBD5E1"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(9.5, 10.5), QPointF(4.2, 16.0))
        p.setPen(QPen(QColor("#7F1D1D"), 0.8))
        head = QRadialGradient(QPointF(12.2, 6.8), 6.0)
        head.setColorAt(0.0, QColor("#FCA5A5"))
        head.setColorAt(0.45, QColor("#EF4444"))
        head.setColorAt(1.0, QColor("#991B1B"))
        p.setBrush(QBrush(head))
        p.drawEllipse(QPointF(12.4, 7.6), 4.2, 4.2)
        return True

    if name == "arrow":
        # 3D beveled glossy crimson arrow
        p.save()
        p.setPen(QPen(QColor("#0F172A"), 0.8))
        ag = QLinearGradient(QPointF(4, 16), QPointF(16, 4))
        ag.setColorAt(0.0, acc.darker(130))
        ag.setColorAt(1.0, acc.lighter(135))
        p.setBrush(QBrush(ag))
        poly = QPolygonF([
            QPointF(4.0, 14.5), QPointF(10.5, 8.0), QPointF(8.2, 5.7),
            QPointF(16.2, 3.8), QPointF(14.3, 11.8), QPointF(12.0, 9.5), QPointF(5.5, 16.0),
        ])
        p.drawPolygon(poly)
        p.restore()
        return True

    if name == "beautify":
        # Golden 3D faceted star
        p.setPen(QPen(QColor("#92400E"), 0.8))
        sg = QLinearGradient(QPointF(3, 3), QPointF(17, 17))
        sg.setColorAt(0.0, QColor("#FEF08A"))
        sg.setColorAt(0.5, QColor("#F59E0B"))
        sg.setColorAt(1.0, QColor("#B45309"))
        p.setBrush(QBrush(sg))
        star = QPainterPath()
        star.moveTo(10.0, 2.8)
        star.quadTo(11.0, 9.0, 17.2, 10.0)
        star.quadTo(11.0, 11.0, 10.0, 17.2)
        star.quadTo(9.0, 11.0, 2.8, 10.0)
        star.quadTo(9.0, 9.0, 10.0, 2.8)
        star.closeSubpath()
        p.drawPath(star)
        return True

    return False


def _draw_steampunk_icon(p: QPainter, name: str) -> bool:
    """Draw Victorian brass/clockwork bespoke icons for Steampunk style."""
    if name == "pen":
        # Victorian quill feather / brass fountain nib!
        p.setPen(QPen(QColor("#FCE3A6"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(QColor("#B45309"))
        path = QPainterPath()
        path.moveTo(4.0, 16.2)
        path.quadTo(6.5, 6.0, 16.2, 3.8)
        path.quadTo(14.5, 11.8, 7.5, 13.8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(4.0, 16.2), QPointF(14.0, 6.2))
        return True

    if name == "beautify":
        # Brass clockwork gear icon!
        p.setPen(QPen(QColor("#FCE3A6"), 1.1))
        p.setBrush(QColor("#C6832B"))
        _draw_gear(p, QPointF(10.0, 10.0), 6.8, 5.0, teeth=8)
        p.setBrush(QColor("#1A120C"))
        p.drawEllipse(QPointF(10.0, 10.0), 2.5, 2.5)
        return True

    if name == "step":
        # Brass medallion with Roman-style serif 'I'
        p.setPen(QPen(QColor("#FCE3A6"), 1.4))
        p.setBrush(QColor("#5C330D"))
        p.drawEllipse(QPointF(10.0, 10.0), 6.2, 6.2)
        p.setPen(QColor("#FCE3A6"))
        p.setFont(QFont("Georgia", 9, QFont.Weight.Bold))
        p.drawText(QRectF(4, 4, 12, 12), Qt.AlignmentFlag.AlignCenter, "I")
        return True

    return False


def _draw_glyph_geometry(p: QPainter, name: str, c: QColor, pen: QPen) -> None:
    """Draw core icon geometry onto p using pen & c."""
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "pen":
        path = QPainterPath()
        path.moveTo(4, 16)
        path.lineTo(6.5, 11.5)
        path.lineTo(14.5, 3.5)
        path.lineTo(16.5, 5.5)
        path.lineTo(8.5, 13.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12.5, 5.5), QPointF(14.5, 7.5))

    elif name == "line":
        p.drawLine(QPointF(4, 16), QPointF(16, 4))

    elif name == "arrow":
        p.drawLine(QPointF(4, 16), QPointF(15.5, 4.5))
        p.drawLine(QPointF(9.5, 4.5), QPointF(15.5, 4.5))
        p.drawLine(QPointF(15.5, 10.5), QPointF(15.5, 4.5))

    elif name == "rect":
        p.drawRoundedRect(QRectF(3.8, 4.8, 12.4, 10.4), 2.0, 2.0)

    elif name == "ellipse":
        p.drawEllipse(QRectF(3.8, 4.8, 12.4, 10.4))

    elif name == "marker":
        p.setPen(QPen(c, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(4.8, 13.2), QPointF(14.2, 5.5))
        p.setPen(QPen(c, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(4.2, 16.2), QPointF(15.8, 16.2))

    elif name == "text":
        p.drawLine(QPointF(4.8, 5.2), QPointF(15.2, 5.2))
        p.drawLine(QPointF(10, 5.2), QPointF(10, 15.6))
        p.drawLine(QPointF(7.5, 15.6), QPointF(12.5, 15.6))

    elif name == "blur":
        p.setPen(Qt.PenStyle.NoPen)
        grid = [
            (0, 0, 220), (1, 0, 90), (2, 0, 180),
            (0, 1, 100), (1, 1, 230), (2, 1, 110),
            (0, 2, 190), (1, 2, 110), (2, 2, 220),
        ]
        cell = 3.6
        ox, oy = 4.4, 4.4
        for gx, gy, alpha in grid:
            cc = QColor(c)
            cc.setAlpha(alpha)
            p.setBrush(cc)
            p.drawRoundedRect(QRectF(ox + gx * cell, oy + gy * cell, cell - 0.8, cell - 0.8), 0.7, 0.7)

    elif name == "undo":
        p.drawLine(QPointF(5, 8), QPointF(12.5, 8))
        p.drawArc(QRectF(9, 8, 6.8, 6.8), -90 * 16, 180 * 16)
        p.drawLine(QPointF(8, 14.8), QPointF(12.5, 14.8))
        p.drawLine(QPointF(5, 8), QPointF(8.0, 5.2))
        p.drawLine(QPointF(5, 8), QPointF(8.0, 10.8))

    elif name == "redo":
        p.drawLine(QPointF(15, 8), QPointF(7.5, 8))
        p.drawArc(QRectF(4.2, 8, 6.8, 6.8), 90 * 16, 180 * 16)
        p.drawLine(QPointF(12, 14.8), QPointF(7.5, 14.8))
        p.drawLine(QPointF(15, 8), QPointF(12.0, 5.2))
        p.drawLine(QPointF(15, 8), QPointF(12.0, 10.8))

    elif name == "copy":
        p.drawRoundedRect(QRectF(7, 7, 8.6, 9.6), 1.6, 1.6)
        path = QPainterPath()
        path.moveTo(7, 13)
        path.lineTo(5.2, 13)
        path.quadTo(4.2, 13, 4.2, 11.8)
        path.lineTo(4.2, 5.0)
        path.quadTo(4.2, 3.8, 5.2, 3.8)
        path.lineTo(11.6, 3.8)
        path.quadTo(12.8, 3.8, 12.8, 5.0)
        path.lineTo(12.8, 7)
        p.drawPath(path)

    elif name == "save":
        p.drawRoundedRect(QRectF(3.8, 3.8, 12.4, 12.4), 1.8, 1.8)
        p.drawRect(QRectF(6.6, 3.8, 6.8, 4.2))
        p.drawRect(QRectF(6.2, 10.8, 7.6, 5.4))

    elif name == "quicksave":
        path = QPainterPath()
        path.moveTo(11.4, 3.2)
        path.lineTo(5.8, 10.8)
        path.lineTo(10.0, 10.8)
        path.lineTo(8.6, 16.8)
        path.lineTo(14.2, 9.2)
        path.lineTo(10.0, 9.2)
        path.closeSubpath()
        p.setBrush(c)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)

    elif name == "print":
        p.drawRect(QRectF(6.2, 3.8, 7.6, 3.8))
        p.drawRoundedRect(QRectF(3.8, 7.6, 12.4, 5.6), 1.4, 1.4)
        p.drawRect(QRectF(6.2, 11.4, 7.6, 4.8))

    elif name == "close":
        p.drawLine(QPointF(5.5, 5.5), QPointF(14.5, 14.5))
        p.drawLine(QPointF(14.5, 5.5), QPointF(5.5, 14.5))

    elif name == "thickness":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(5.5, 10), 1.6, 1.6)
        p.drawEllipse(QPointF(10, 10), 2.5, 2.5)
        p.drawEllipse(QPointF(15, 10), 3.3, 3.3)

    elif name == "select":
        path = QPainterPath()
        path.moveTo(5.5, 3.8)
        path.lineTo(5.5, 15.0)
        path.lineTo(8.8, 12.2)
        path.lineTo(11.3, 16.2)
        path.lineTo(13.0, 15.2)
        path.lineTo(10.5, 11.2)
        path.lineTo(14.8, 10.8)
        path.closeSubpath()
        p.drawPath(path)

    elif name == "step":
        p.drawEllipse(QRectF(3.8, 3.8, 12.4, 12.4))
        p.drawLine(QPointF(10.2, 7.0), QPointF(10.2, 13.2))
        p.drawLine(QPointF(8.6, 8.2), QPointF(10.2, 7.0))
        p.drawLine(QPointF(8.6, 13.2), QPointF(11.8, 13.2))

    elif name == "pin":
        p.drawLine(QPointF(12.0, 4.0), QPointF(16.0, 8.0))
        p.drawLine(QPointF(13.2, 5.2), QPointF(9.0, 9.6))
        p.drawLine(QPointF(14.6, 6.6), QPointF(10.4, 11.0))
        p.drawLine(QPointF(7.4, 8.0), QPointF(12.0, 12.6))
        p.drawLine(QPointF(9.5, 10.5), QPointF(4.4, 15.6))

    elif name == "ocr":
        p.drawLine(QPointF(3.8, 6.8), QPointF(3.8, 4.0))
        p.drawLine(QPointF(3.8, 4.0), QPointF(6.6, 4.0))
        p.drawLine(QPointF(13.4, 4.0), QPointF(16.2, 4.0))
        p.drawLine(QPointF(16.2, 4.0), QPointF(16.2, 6.8))
        p.drawLine(QPointF(3.8, 13.2), QPointF(3.8, 16.0))
        p.drawLine(QPointF(3.8, 16.0), QPointF(6.6, 16.0))
        p.drawLine(QPointF(13.4, 16.0), QPointF(16.2, 16.0))
        p.drawLine(QPointF(16.2, 16.0), QPointF(16.2, 13.2))
        p.drawLine(QPointF(6.6, 7.8), QPointF(13.4, 7.8))
        p.drawLine(QPointF(6.6, 10.4), QPointF(13.4, 10.4))
        p.drawLine(QPointF(6.6, 13.0), QPointF(11.0, 13.0))

    elif name == "beautify":
        star = QPainterPath()
        star.moveTo(10.0, 3.2)
        star.quadTo(10.5, 9.5, 16.8, 10.0)
        star.quadTo(10.5, 10.5, 10.0, 16.8)
        star.quadTo(9.5, 10.5, 3.2, 10.0)
        star.quadTo(9.5, 9.5, 10.0, 3.2)
        star.closeSubpath()
        p.drawPath(star)

    elif name == "spotlight":
        p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 120), 1.4, Qt.PenStyle.DashLine))
        p.drawRoundedRect(QRectF(3.5, 4.0, 13.0, 12.0), 2.0, 2.0)
        p.setPen(pen)
        p.drawRoundedRect(QRectF(6.8, 7.0, 6.4, 6.0), 1.4, 1.4)

    elif name == "fill":
        p.setPen(QPen(c, 1.5))
        p.setBrush(QColor(c.red(), c.green(), c.blue(), 190))
        p.drawRoundedRect(QRectF(4.5, 4.5, 11.0, 11.0), 2.4, 2.4)

    elif name == "qr":
        p.drawRect(QRectF(3.8, 3.8, 4.6, 4.6))
        p.drawRect(QRectF(11.6, 3.8, 4.6, 4.6))
        p.drawRect(QRectF(3.8, 11.6, 4.6, 4.6))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawRect(QRectF(11.6, 11.6, 2.1, 2.1))
        p.drawRect(QRectF(14.2, 14.2, 2.1, 2.1))
        p.drawRect(QRectF(14.2, 11.6, 2.1, 2.1))
        p.drawRect(QRectF(11.6, 14.2, 2.1, 2.1))

    elif name == "record":
        p.setPen(QPen(c, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(3.5, 3.5, 13.0, 13.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#EF4444"))
        p.drawEllipse(QRectF(6.8, 6.8, 6.4, 6.4))

    elif name == "edit":
        p.drawRoundedRect(QRectF(3.8, 5.2, 11.0, 11.0), 2.0, 2.0)
        p.drawLine(QPointF(9.5, 10.5), QPointF(16.0, 4.0))
        p.drawLine(QPointF(13.8, 4.0), QPointF(16.0, 6.2))

    elif name == "scroll":
        p.drawRoundedRect(QRectF(5.2, 3.2, 9.6, 13.6), 2.4, 2.4)
        p.drawLine(QPointF(10.0, 6.0), QPointF(10.0, 13.8))
        p.drawLine(QPointF(7.6, 11.4), QPointF(10.0, 14.0))
        p.drawLine(QPointF(12.4, 11.4), QPointF(10.0, 14.0))

    elif name == "shapes":
        # Composite multi-shape glyph: triangle + overlapping circle + small square
        tri = QPolygonF([QPointF(7.2, 3.2), QPointF(11.4, 10.2), QPointF(3.0, 10.2)])
        p.drawPolygon(tri)
        p.drawEllipse(QRectF(10.0, 9.6, 6.6, 6.6))
        p.drawRoundedRect(QRectF(3.4, 11.6, 5.2, 5.0), 1.0, 1.0)

    elif name == "sticker":
        # Peeled happy sticker circle with folded corner
        p.drawEllipse(QRectF(3.4, 3.4, 13.2, 13.2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(7.8, 8.2), 1.15, 1.15)
        p.drawEllipse(QPointF(12.2, 8.2), 1.15, 1.15)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        smile = QPainterPath()
        smile.moveTo(7.0, 11.5)
        smile.quadTo(10.0, 14.2, 13.0, 11.5)
        p.drawPath(smile)


def make_tool_icon(
    name: str,
    color: str = "#E2E8F0",
    size: int = 20,
    style: str = "modern",
    accent: str = "#6366F1",
) -> QIcon:
    """Draw a genuinely style-distinct icon across Modern, Liquid Glass, Skeuomorphism, Cyberpunk & Steampunk."""
    dpr = 2
    s = size * dpr
    pm = QPixmap(s, s)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    c = QColor(color)
    acc = QColor(accent) if QColor(accent).isValid() else QColor("#6366F1")

    if style == "glass":
        # Liquid Glass droplet plaque + luminous specular reflection + crisp glowing white glyph
        g_bg = QLinearGradient(QPointF(0, 0.5), QPointF(0, 19.5))
        g_bg.setColorAt(0.0, QColor(255, 255, 255, 92))
        g_bg.setColorAt(0.45, QColor(255, 255, 255, 28))
        g_bg.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 38))
        p.setPen(QPen(QColor(255, 255, 255, 165), 1.0))
        p.setBrush(QBrush(g_bg))
        p.drawRoundedRect(QRectF(0.6, 0.6, 18.8, 18.8), 7.2, 7.2)
        c_gl = QColor("#FFFFFF") if color == "#E2E8F0" else c
        pen = QPen(c_gl, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        _draw_glyph_geometry(p, name, c_gl, pen)

    elif style == "skeuo":
        # Brushed-metal 3D hardware keycap + real 3D physical mini-objects!
        bg_g = QLinearGradient(QPointF(0, 0.5), QPointF(0, 19.5))
        bg_g.setColorAt(0.0, QColor("#8D96A8"))
        bg_g.setColorAt(0.48, QColor("#4A515F"))
        bg_g.setColorAt(0.52, QColor("#3A404C"))
        bg_g.setColorAt(1.0, QColor("#252932"))
        p.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
        p.setBrush(QBrush(bg_g))
        p.drawRoundedRect(QRectF(0.6, 0.6, 18.8, 18.8), 4.5, 4.5)
        p.setPen(QPen(QColor(0, 0, 0, 160), 1.1))
        p.drawLine(QPointF(2.5, 19.0), QPointF(17.5, 19.0))
        if not _draw_skeuo_physical_icon(p, name, acc):
            # 3D carved drop-shadow + metallic highlight glyph
            p.save()
            p.translate(0.0, 0.9)
            _draw_glyph_geometry(p, name, QColor(0, 0, 0, 160), QPen(QColor(0, 0, 0, 160), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.restore()
            _draw_glyph_geometry(p, name, c, QPen(c, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    elif style == "cyberpunk":
        # Night-City Tactical HUD plate with chamfered corners + RGB chromatic aberration split!
        hud = QPainterPath()
        hud.moveTo(4.0, 0.8)
        hud.lineTo(19.2, 0.8)
        hud.lineTo(19.2, 16.0)
        hud.lineTo(16.0, 19.2)
        hud.lineTo(0.8, 19.2)
        hud.lineTo(0.8, 4.0)
        hud.closeSubpath()
        p.setBrush(QColor(8, 10, 24, 210))
        p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 170), 1.0))
        p.drawPath(hud)
        # Yellow top-left HUD corner tick
        p.setPen(QPen(QColor("#FCEE0A"), 1.5))
        p.drawLine(QPointF(4.0, 0.8), QPointF(9.0, 0.8))

        # Chromatic aberration magenta offset layer
        p.save()
        p.translate(1.0, 0.6)
        _draw_glyph_geometry(p, name, QColor(255, 0, 85, 145), QPen(QColor(255, 0, 85, 145), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        p.restore()

        c_cy = QColor("#00F0FF") if color == "#E2E8F0" else c
        _draw_glyph_geometry(p, name, c_cy, QPen(c_cy, 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))

    elif style == "steampunk":
        # Burnished antique brass plate with 4 hammered copper rivets + Victorian motifs!
        b_g = QLinearGradient(QPointF(0, 0.5), QPointF(19.5, 19.5))
        b_g.setColorAt(0.0, QColor("#7A5226"))
        b_g.setColorAt(0.45, QColor("#3D2612"))
        b_g.setColorAt(1.0, QColor("#1F130A"))
        p.setPen(QPen(QColor("#E5B45C"), 1.25))
        p.setBrush(QBrush(b_g))
        p.drawRoundedRect(QRectF(0.8, 0.8, 18.4, 18.4), 2.8, 2.8)
        # 4 gleaming brass rivets
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FCE3A6"))
        for rx, ry in ((2.6, 2.6), (17.4, 2.6), (2.6, 17.4), (17.4, 17.4)):
            p.drawEllipse(QPointF(rx, ry), 0.95, 0.95)
        if not _draw_steampunk_icon(p, name):
            c_sp = QColor("#FCE3A6") if color == "#E2E8F0" else c
            p.save()
            p.translate(0.6, 0.8)
            _draw_glyph_geometry(p, name, QColor(20, 10, 4, 170), QPen(QColor(20, 10, 4, 170), 1.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.restore()
            _draw_glyph_geometry(p, name, c_sp, QPen(c_sp, 1.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    else:
        pen = QPen(c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        _draw_glyph_geometry(p, name, c, pen)

    p.end()
    return QIcon(pm)
