"""Annotation items, 20 geometric vector shapes, stickers, and HiDPI renderer for LumenShot."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

# 20 distinct vector shapes for the Shape Picker
SHAPE_CATALOG: List[Tuple[str, str]] = [
    ("rect", "Прямоугольник"),
    ("rounded_rect", "Скруглённый прямоугольник"),
    ("ellipse", "Эллипс / Круг"),
    ("triangle", "Треугольник"),
    ("right_triangle", "Прямоугольный треугольник"),
    ("diamond", "Ромб"),
    ("pentagon", "Пятиугольник"),
    ("hexagon", "Шестиугольник"),
    ("octagon", "Восьмиугольник"),
    ("star5", "Звезда (5 лучей)"),
    ("star6", "Звезда (6 лучей)"),
    ("heart", "Сердце"),
    ("speech", "Облачко диалога"),
    ("cloud", "Облако"),
    ("lightning", "Молния"),
    ("plus", "Плюс"),
    ("check", "Галочка"),
    ("cross", "Крестик"),
    ("block_arrow", "Широкая стрелка"),
    ("shield", "Щит"),
]

STROKE_ONLY_SHAPES = {"check", "cross"}


@dataclass
class Annotation:
    tool: str  # "pen" | "line" | "arrow" | "rect" | "ellipse" | "shape" | "sticker" | "marker" | "text" | "blur" | "step" | "spotlight"
    color: QColor
    width: int
    points: List[QPointF] = field(default_factory=list)
    text: str = ""
    font_size: int = 20
    reversed: bool = False
    step_number: int = 1
    filled: bool = False
    shape_kind: str = "rect"
    sticker_id: str = ""

    def bounding_rect(self) -> QRectF:
        return annotation_visual_rect(self)


def _regular_polygon_path(rect: QRectF, sides: int, start_deg: float = -90.0) -> QPainterPath:
    cx, cy = rect.center().x(), rect.center().y()
    rx, ry = rect.width() / 2.0, rect.height() / 2.0
    path = QPainterPath()
    for i in range(sides):
        ang = math.radians(start_deg + i * (360.0 / sides))
        pt = QPointF(cx + math.cos(ang) * rx, cy + math.sin(ang) * ry)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


def _star_path(rect: QRectF, points_count: int, inner_ratio: float = 0.42) -> QPainterPath:
    cx, cy = rect.center().x(), rect.center().y()
    rx, ry = rect.width() / 2.0, rect.height() / 2.0
    path = QPainterPath()
    total = points_count * 2
    for i in range(total):
        ang = math.radians(-90.0 + i * (360.0 / total))
        scale = 1.0 if i % 2 == 0 else inner_ratio
        pt = QPointF(cx + math.cos(ang) * rx * scale, cy + math.sin(ang) * ry * scale)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


def build_shape_path(shape_kind: str, rect: QRectF) -> QPainterPath:
    """Build a crisp vector QPainterPath for any of the 20 shapes inside rect."""
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    path = QPainterPath()

    if shape_kind == "rect":
        path.addRoundedRect(rect, 2.5, 2.5)
    elif shape_kind == "rounded_rect":
        rad = min(w, h) * 0.26
        path.addRoundedRect(rect, rad, rad)
    elif shape_kind == "ellipse":
        path.addEllipse(rect)
    elif shape_kind == "triangle":
        path.moveTo(x + w * 0.5, y)
        path.lineTo(x + w, y + h)
        path.lineTo(x, y + h)
        path.closeSubpath()
    elif shape_kind == "right_triangle":
        path.moveTo(x, y)
        path.lineTo(x + w, y + h)
        path.lineTo(x, y + h)
        path.closeSubpath()
    elif shape_kind == "diamond":
        path.moveTo(x + w * 0.5, y)
        path.lineTo(x + w, y + h * 0.5)
        path.lineTo(x + w * 0.5, y + h)
        path.lineTo(x, y + h * 0.5)
        path.closeSubpath()
    elif shape_kind == "pentagon":
        return _regular_polygon_path(rect, 5, -90.0)
    elif shape_kind == "hexagon":
        return _regular_polygon_path(rect, 6, -90.0)
    elif shape_kind == "octagon":
        return _regular_polygon_path(rect, 8, -67.5)
    elif shape_kind == "star5":
        return _star_path(rect, 5, 0.40)
    elif shape_kind == "star6":
        return _star_path(rect, 6, 0.50)
    elif shape_kind == "heart":
        path.moveTo(x + w * 0.50, y + h * 0.92)
        path.cubicTo(
            x + w * 0.04, y + h * 0.62,
            x - w * 0.02, y + h * 0.14,
            x + w * 0.27, y + h * 0.08,
        )
        path.cubicTo(
            x + w * 0.41, y + h * 0.05,
            x + w * 0.50, y + h * 0.22,
            x + w * 0.50, y + h * 0.26,
        )
        path.cubicTo(
            x + w * 0.50, y + h * 0.22,
            x + w * 0.59, y + h * 0.05,
            x + w * 0.73, y + h * 0.08,
        )
        path.cubicTo(
            x + w * 1.02, y + h * 0.14,
            x + w * 0.96, y + h * 0.62,
            x + w * 0.50, y + h * 0.92,
        )
        path.closeSubpath()
    elif shape_kind == "speech":
        bh = h * 0.76
        r = min(w, bh) * 0.18
        path.moveTo(x + r, y)
        path.lineTo(x + w - r, y)
        path.quadTo(x + w, y, x + w, y + r)
        path.lineTo(x + w, y + bh - r)
        path.quadTo(x + w, y + bh, x + w - r, y + bh)
        path.lineTo(x + w * 0.40, y + bh)
        path.lineTo(x + w * 0.18, y + h)
        path.lineTo(x + w * 0.23, y + bh)
        path.lineTo(x + r, y + bh)
        path.quadTo(x, y + bh, x, y + bh - r)
        path.lineTo(x, y + r)
        path.quadTo(x, y, x + r, y)
        path.closeSubpath()
    elif shape_kind == "cloud":
        path.moveTo(x + w * 0.24, y + h * 0.84)
        path.cubicTo(x + w * 0.04, y + h * 0.84, x + w * 0.02, y + h * 0.54, x + w * 0.18, y + h * 0.48)
        path.cubicTo(x + w * 0.14, y + h * 0.24, x + w * 0.38, y + h * 0.12, x + w * 0.54, y + h * 0.24)
        path.cubicTo(x + w * 0.68, y + h * 0.12, x + w * 0.90, y + h * 0.26, x + w * 0.84, y + h * 0.48)
        path.cubicTo(x + w * 0.98, y + h * 0.54, x + w * 0.96, y + h * 0.84, x + w * 0.78, y + h * 0.84)
        path.closeSubpath()
    elif shape_kind == "lightning":
        pts = [
            QPointF(x + w * 0.58, y + h * 0.02),
            QPointF(x + w * 0.16, y + h * 0.54),
            QPointF(x + w * 0.48, y + h * 0.54),
            QPointF(x + w * 0.36, y + h * 0.98),
            QPointF(x + w * 0.86, y + h * 0.42),
            QPointF(x + w * 0.54, y + h * 0.42),
        ]
        path.addPolygon(QPolygonF(pts))
        path.closeSubpath()
    elif shape_kind == "plus":
        t = 0.34
        pts = [
            QPointF(x + w * t, y),
            QPointF(x + w * (1 - t), y),
            QPointF(x + w * (1 - t), y + h * t),
            QPointF(x + w, y + h * t),
            QPointF(x + w, y + h * (1 - t)),
            QPointF(x + w * (1 - t), y + h * (1 - t)),
            QPointF(x + w * (1 - t), y + h),
            QPointF(x + w * t, y + h),
            QPointF(x + w * t, y + h * (1 - t)),
            QPointF(x, y + h * (1 - t)),
            QPointF(x, y + h * t),
            QPointF(x + w * t, y + h * t),
        ]
        path.addPolygon(QPolygonF(pts))
        path.closeSubpath()
    elif shape_kind == "check":
        path.moveTo(x + w * 0.10, y + h * 0.54)
        path.lineTo(x + w * 0.40, y + h * 0.84)
        path.lineTo(x + w * 0.90, y + h * 0.18)
    elif shape_kind == "cross":
        path.moveTo(x + w * 0.14, y + h * 0.14)
        path.lineTo(x + w * 0.86, y + h * 0.86)
        path.moveTo(x + w * 0.86, y + h * 0.14)
        path.lineTo(x + w * 0.14, y + h * 0.86)
    elif shape_kind == "block_arrow":
        pts = [
            QPointF(x, y + h * 0.30),
            QPointF(x + w * 0.56, y + h * 0.30),
            QPointF(x + w * 0.56, y + h * 0.08),
            QPointF(x + w, y + h * 0.50),
            QPointF(x + w * 0.56, y + h * 0.92),
            QPointF(x + w * 0.56, y + h * 0.70),
            QPointF(x, y + h * 0.70),
        ]
        path.addPolygon(QPolygonF(pts))
        path.closeSubpath()
    elif shape_kind == "shield":
        path.moveTo(x + w * 0.50, y + h * 0.02)
        path.lineTo(x + w * 0.94, y + h * 0.18)
        path.lineTo(x + w * 0.90, y + h * 0.52)
        path.cubicTo(x + w * 0.86, y + h * 0.76, x + w * 0.66, y + h * 0.92, x + w * 0.50, y + h * 0.98)
        path.cubicTo(x + w * 0.34, y + h * 0.92, x + w * 0.14, y + h * 0.76, x + w * 0.10, y + h * 0.52)
        path.lineTo(x + w * 0.06, y + h * 0.18)
        path.closeSubpath()
    else:
        path.addRoundedRect(rect, 2.5, 2.5)

    return path


def _point_to_segment_dist(p: QPointF, a: QPointF, b: QPointF) -> float:
    dx = b.x() - a.x()
    dy = b.y() - a.y()
    seg_sq = dx * dx + dy * dy
    if seg_sq < 1e-6:
        return math.hypot(p.x() - a.x(), p.y() - a.y())
    t = max(0.0, min(1.0, ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / seg_sq))
    return math.hypot(p.x() - (a.x() + t * dx), p.y() - (a.y() + t * dy))


def step_badge_radius(ann: Annotation) -> float:
    return max(13.0, min(28.0, 11.0 + ann.width * 1.15))


def annotation_visual_rect(ann: Annotation) -> QRectF:
    """Return a clean visual bounding rect for selection highlight & hit-testing."""
    if not ann.points:
        return QRectF()
    if ann.tool == "step":
        r = step_badge_radius(ann)
        c = ann.points[0]
        return QRectF(c.x() - r, c.y() - r, r * 2, r * 2)
    if ann.tool == "sticker" and len(ann.points) >= 2:
        return QRectF(ann.points[0], ann.points[-1]).normalized()
    if ann.tool == "text":
        font = QFont("Segoe UI", ann.font_size, QFont.Weight.DemiBold)
        fm = QFontMetricsF(font)
        w = max(20.0, fm.horizontalAdvance(ann.text))
        ascent = fm.ascent()
        descent = fm.descent()
        p0 = ann.points[0]
        if ann.filled:
            return QRectF(p0.x() - 10, p0.y() - ascent - 6, w + 20, ascent + descent + 12)
        return QRectF(p0.x() - 2, p0.y() - ascent - 2, w + 4, ascent + descent + 4)

    xs = [p.x() for p in ann.points]
    ys = [p.y() for p in ann.points]
    pad = max(6.0, ann.width * 1.5)
    return QRectF(min(xs) - pad, min(ys) - pad, (max(xs) - min(xs)) + pad * 2, (max(ys) - min(ys)) + pad * 2)


def hit_test_annotation(ann: Annotation, pt: QPointF) -> bool:
    """Return True if pt hits this annotation."""
    if not ann.points:
        return False
    tol = max(10.0, ann.width * 2.2)

    if ann.tool == "step":
        r = step_badge_radius(ann) + 4.0
        return math.hypot(pt.x() - ann.points[0].x(), pt.y() - ann.points[0].y()) <= r

    if ann.tool in ("text", "blur", "spotlight", "sticker"):
        return annotation_visual_rect(ann).adjusted(-4, -4, 4, 4).contains(pt)

    if ann.tool in ("line", "arrow") and len(ann.points) >= 2:
        return _point_to_segment_dist(pt, ann.points[0], ann.points[-1]) <= tol

    if ann.tool in ("pen", "marker"):
        if len(ann.points) == 1:
            return math.hypot(pt.x() - ann.points[0].x(), pt.y() - ann.points[0].y()) <= tol
        m_tol = max(14.0, ann.width * 2.5) if ann.tool == "marker" else tol
        for i in range(1, len(ann.points)):
            if _point_to_segment_dist(pt, ann.points[i - 1], ann.points[i]) <= m_tol:
                return True
        return False

    if ann.tool in ("rect", "ellipse", "shape") and len(ann.points) >= 2:
        r = QRectF(ann.points[0], ann.points[-1]).normalized()
        kind = ann.shape_kind if ann.tool == "shape" else ann.tool
        if ann.filled and kind not in STROKE_ONLY_SHAPES:
            return r.adjusted(-4, -4, 4, 4).contains(pt)
        if kind == "rect":
            outer = r.adjusted(-tol, -tol, tol, tol)
            inner = r.adjusted(tol, tol, -tol, -tol)
            if not outer.contains(pt):
                return False
            if inner.width() > 0 and inner.height() > 0 and inner.contains(pt):
                return False
            return True
        if kind == "ellipse":
            rx = max(1.0, r.width() / 2.0)
            ry = max(1.0, r.height() / 2.0)
            cx, cy = r.center().x(), r.center().y()
            if rx < tol or ry < tol:
                return r.adjusted(-tol, -tol, tol, tol).contains(pt)
            outer_rx, outer_ry = rx + tol, ry + tol
            inner_rx, inner_ry = max(1.0, rx - tol), max(1.0, ry - tol)
            in_outer = ((pt.x() - cx) / outer_rx) ** 2 + ((pt.y() - cy) / outer_ry) ** 2 <= 1.0
            in_inner = ((pt.x() - cx) / inner_rx) ** 2 + ((pt.y() - cy) / inner_ry) ** 2 < 1.0
            return in_outer and not in_inner
        # General vector shapes: hit-test bounding box with slight tolerance
        return r.adjusted(-6, -6, 6, 6).contains(pt)

    return annotation_visual_rect(ann).contains(pt)


def translate_annotation(ann: Annotation, delta: QPointF) -> None:
    """Move an annotation in-place by delta."""
    ann.points = [p + delta for p in ann.points]


def draw_annotation(
    painter: QPainter,
    ann: Annotation,
    source_pixmap: Optional[QPixmap] = None,
    dpr: float = 1.0,
    offset: QPointF = QPointF(0, 0),
) -> None:
    """Draw a single annotation onto painter. Coordinates are shifted by -offset."""
    if not ann.points:
        return

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    pts = [p - offset for p in ann.points]

    if ann.tool == "pen":
        pen = QPen(
            ann.color,
            ann.width,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if len(pts) == 1:
            painter.drawPoint(pts[0])
        else:
            path = QPainterPath(pts[0])
            for i in range(1, len(pts)):
                prev = pts[i - 1]
                curr = pts[i]
                mid = QPointF((prev.x() + curr.x()) / 2, (prev.y() + curr.y()) / 2)
                path.quadTo(prev, mid)
            path.lineTo(pts[-1])
            painter.drawPath(path)

    elif ann.tool == "marker":
        col = QColor(ann.color)
        col.setAlpha(105)
        pen = QPen(
            col,
            max(14, ann.width * 4),
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if len(pts) == 1:
            painter.drawPoint(pts[0])
        else:
            path = QPainterPath(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            painter.drawPath(path)

    elif ann.tool == "line" and len(pts) >= 2:
        pen = QPen(ann.color, ann.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(pts[0], pts[-1])

    elif ann.tool == "arrow" and len(pts) >= 2:
        p1, p2 = (pts[-1], pts[0]) if ann.reversed else (pts[0], pts[-1])
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        length = math.hypot(dx, dy)
        if length > 1.0:
            angle = math.atan2(dy, dx)
            head_len = max(14.0, ann.width * 3.8)
            head_angle = math.radians(26)

            shaft_end = QPointF(
                p2.x() - math.cos(angle) * (head_len * 0.65),
                p2.y() - math.sin(angle) * (head_len * 0.65),
            )
            pen = QPen(ann.color, ann.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(p1, shaft_end)

            wing1 = QPointF(
                p2.x() - head_len * math.cos(angle - head_angle),
                p2.y() - head_len * math.sin(angle - head_angle),
            )
            wing2 = QPointF(
                p2.x() - head_len * math.cos(angle + head_angle),
                p2.y() - head_len * math.sin(angle + head_angle),
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ann.color)
            painter.drawPolygon(QPolygonF([p2, wing1, wing2]))

    elif ann.tool in ("rect", "ellipse", "shape") and len(pts) >= 2:
        rect = QRectF(pts[0], pts[-1]).normalized()
        kind = ann.shape_kind if ann.tool == "shape" else ann.tool
        if rect.width() >= 1.0 or rect.height() >= 1.0:
            path = build_shape_path(kind, rect)
            if kind in STROKE_ONLY_SHAPES:
                stroke_w = max(ann.width, int(round(ann.width * (1.8 if ann.filled else 1.15))))
                pen = QPen(
                    ann.color,
                    stroke_w,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
            elif ann.filled:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(ann.color)
                painter.drawPath(path)
            else:
                pen = QPen(
                    ann.color,
                    ann.width,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)

    elif ann.tool == "sticker" and ann.sticker_id and len(pts) >= 2:
        rect = QRectF(pts[0], pts[-1]).normalized()
        if rect.width() >= 4.0 and rect.height() >= 4.0:
            from .stickers import draw_sticker

            draw_sticker(painter, ann.sticker_id, rect)

    elif ann.tool == "blur" and len(pts) >= 2 and source_pixmap is not None:
        logical_src_rect = QRectF(ann.points[0], ann.points[-1]).normalized()
        dest_rect = QRectF(pts[0], pts[-1]).normalized()
        if logical_src_rect.width() >= 2 and logical_src_rect.height() >= 2:
            px_rect = QRect(
                int(round(logical_src_rect.x() * dpr)),
                int(round(logical_src_rect.y() * dpr)),
                max(1, int(round(logical_src_rect.width() * dpr))),
                max(1, int(round(logical_src_rect.height() * dpr))),
            )
            src_img = source_pixmap.toImage()
            clamped = px_rect.intersected(src_img.rect())
            if not clamped.isEmpty():
                patch = src_img.copy(clamped)
                block = max(6, int(round((ann.width * 2.5) * dpr)))
                small_w = max(1, patch.width() // block)
                small_h = max(1, patch.height() // block)
                tiny = patch.scaled(
                    small_w,
                    small_h,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                pixelated = tiny.scaled(
                    patch.width(),
                    patch.height(),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
                painter.drawImage(dest_rect, pixelated)

    elif ann.tool == "text" and ann.text:
        font = QFont("Segoe UI", ann.font_size, QFont.Weight.DemiBold)
        painter.setFont(font)
        if ann.filled:
            fm = QFontMetricsF(font)
            tw = fm.horizontalAdvance(ann.text)
            pill = QRectF(
                pts[0].x() - 10,
                pts[0].y() - fm.ascent() - 5,
                tw + 20,
                fm.ascent() + fm.descent() + 10,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 90))
            painter.drawRoundedRect(pill.translated(0, 2), 8.0, 8.0)
            painter.setBrush(ann.color)
            painter.drawRoundedRect(pill, 8.0, 8.0)
            fg = QColor("#0F172A") if ann.color.lightness() > 190 else QColor("#FFFFFF")
            painter.setPen(fg)
            painter.drawText(pts[0], ann.text)
        else:
            shadow_color = QColor(0, 0, 0, 160) if ann.color.lightness() > 90 else QColor(255, 255, 255, 160)
            painter.setPen(shadow_color)
            painter.drawText(pts[0] + QPointF(1.5, 1.5), ann.text)
            painter.setPen(ann.color)
            painter.drawText(pts[0], ann.text)

    elif ann.tool == "step":
        c = pts[0]
        r = step_badge_radius(ann)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 110))
        painter.drawEllipse(c + QPointF(0, 2.0), r + 0.8, r + 0.8)

        painter.setPen(QPen(QColor("#FFFFFF"), 2.0))
        painter.setBrush(ann.color)
        painter.drawEllipse(c, r, r)

        num_str = str(ann.step_number)
        font_pt = max(9, int(round(r * (0.72 if len(num_str) == 1 else 0.58))))
        font = QFont("Segoe UI", font_pt, QFont.Weight.Bold)
        painter.setFont(font)
        text_col = QColor("#0F172A") if ann.color.lightness() > 195 else QColor("#FFFFFF")
        painter.setPen(text_col)
        painter.drawText(QRectF(c.x() - r, c.y() - r, r * 2, r * 2), Qt.AlignmentFlag.AlignCenter, num_str)

    painter.restore()


def draw_spotlights(
    painter: QPainter,
    bounds_rect: QRectF,
    annotations: List[Annotation],
    offset: QPointF = QPointF(0, 0),
) -> None:
    """Dim everything inside bounds_rect EXCEPT spotlight cutout rectangles."""
    spotlights = [a for a in annotations if a.tool == "spotlight" and len(a.points) >= 2]
    if not spotlights:
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRect(bounds_rect)
    cutouts: List[QRectF] = []
    for sp in spotlights:
        r = QRectF(sp.points[0] - offset, sp.points[-1] - offset).normalized()
        if r.width() >= 2 and r.height() >= 2:
            path.addRoundedRect(r, 6.0, 6.0)
            cutouts.append(r)
    path.setFillRule(Qt.FillRule.OddEvenFill)
    painter.fillPath(path, QColor(8, 12, 22, 148))
    painter.setPen(QPen(QColor(255, 255, 255, 130), 1.4))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for r in cutouts:
        painter.drawRoundedRect(r, 6.0, 6.0)
    painter.restore()


def render_annotated_image(
    source_pixmap: QPixmap,
    selection_logical: QRect,
    annotations: List[Annotation],
    dpr: float,
) -> QImage:
    """Render the cropped region + all vector annotations at native HiDPI resolution."""
    if selection_logical.isEmpty():
        return QImage()

    phys_w = max(1, int(round(selection_logical.width() * dpr)))
    phys_h = max(1, int(round(selection_logical.height() * dpr)))

    result = QImage(phys_w, phys_h, QImage.Format.Format_ARGB32_Premultiplied)
    result.setDevicePixelRatio(dpr)
    result.fill(Qt.GlobalColor.transparent)

    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    src_px_rect = QRectF(
        selection_logical.x() * dpr,
        selection_logical.y() * dpr,
        selection_logical.width() * dpr,
        selection_logical.height() * dpr,
    )
    target_logical = QRectF(0, 0, selection_logical.width(), selection_logical.height())
    painter.drawPixmap(target_logical, source_pixmap, src_px_rect)

    offset = QPointF(selection_logical.topLeft())
    draw_spotlights(painter, target_logical, annotations, offset=offset)
    for ann in annotations:
        if ann.tool != "spotlight":
            draw_annotation(painter, ann, source_pixmap=source_pixmap, dpr=dpr, offset=offset)

    painter.end()
    result.setDevicePixelRatio(1.0)
    return result
