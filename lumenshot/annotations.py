"""Annotation items and high-DPI painter renderer for LumenShot."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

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


@dataclass
class Annotation:
    tool: str  # "pen" | "line" | "arrow" | "rect" | "ellipse" | "marker" | "text" | "blur" | "step" | "spotlight"
    color: QColor
    width: int
    points: List[QPointF] = field(default_factory=list)
    text: str = ""
    font_size: int = 20
    reversed: bool = False
    step_number: int = 1
    filled: bool = False

    def bounding_rect(self) -> QRectF:
        return annotation_visual_rect(self)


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

    if ann.tool in ("text", "blur", "spotlight"):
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

    if ann.tool == "rect" and len(ann.points) >= 2:
        r = QRectF(ann.points[0], ann.points[-1]).normalized()
        if ann.filled:
            return r.adjusted(-4, -4, 4, 4).contains(pt)
        outer = r.adjusted(-tol, -tol, tol, tol)
        inner = r.adjusted(tol, tol, -tol, -tol)
        if not outer.contains(pt):
            return False
        if inner.width() > 0 and inner.height() > 0 and inner.contains(pt):
            return False
        return True

    if ann.tool == "ellipse" and len(ann.points) >= 2:
        r = QRectF(ann.points[0], ann.points[-1]).normalized()
        rx = max(1.0, r.width() / 2.0)
        ry = max(1.0, r.height() / 2.0)
        cx, cy = r.center().x(), r.center().y()
        if ann.filled:
            return ((pt.x() - cx) / (rx + 4.0)) ** 2 + ((pt.y() - cy) / (ry + 4.0)) ** 2 <= 1.0
        norm = ((pt.x() - cx) / rx) ** 2 + ((pt.y() - cy) / ry) ** 2
        if rx < tol or ry < tol:
            return r.adjusted(-tol, -tol, tol, tol).contains(pt)
        outer_rx, outer_ry = rx + tol, ry + tol
        inner_rx, inner_ry = max(1.0, rx - tol), max(1.0, ry - tol)
        in_outer = ((pt.x() - cx) / outer_rx) ** 2 + ((pt.y() - cy) / outer_ry) ** 2 <= 1.0
        in_inner = ((pt.x() - cx) / inner_rx) ** 2 + ((pt.y() - cy) / inner_ry) ** 2 < 1.0
        return in_outer and not in_inner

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

            # Shorten shaft slightly so it meets arrowhead cleanly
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

    elif ann.tool == "rect" and len(pts) >= 2:
        rect = QRectF(pts[0], pts[-1]).normalized()
        if ann.filled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ann.color)
            painter.drawRoundedRect(rect, 4.0, 4.0)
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
            painter.drawRoundedRect(rect, 3.0, 3.0)

    elif ann.tool == "ellipse" and len(pts) >= 2:
        rect = QRectF(pts[0], pts[-1]).normalized()
        if ann.filled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ann.color)
            painter.drawEllipse(rect)
        else:
            pen = QPen(ann.color, ann.width, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rect)

    elif ann.tool == "blur" and len(pts) >= 2 and source_pixmap is not None:
        # Pixelate region from the original un-dimmed desktop snapshot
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
            # Subtle drop shadow for legibility on any background
            shadow_color = QColor(0, 0, 0, 160) if ann.color.lightness() > 90 else QColor(255, 255, 255, 160)
            painter.setPen(shadow_color)
            painter.drawText(pts[0] + QPointF(1.5, 1.5), ann.text)
            painter.setPen(ann.color)
            painter.drawText(pts[0], ann.text)

    elif ann.tool == "step":
        c = pts[0]
        r = step_badge_radius(ann)
        # Subtle elevation shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 110))
        painter.drawEllipse(c + QPointF(0, 2.0), r + 0.8, r + 0.8)

        # Badge circle with crisp white ring
        painter.setPen(QPen(QColor("#FFFFFF"), 2.0))
        painter.setBrush(ann.color)
        painter.drawEllipse(c, r, r)

        # Centered bold number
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
