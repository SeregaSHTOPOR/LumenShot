"""Lazy-loaded standalone on-screen measurement instruments with 5 completely distinct visual worlds:
- modern    : Clean dark Fluent precision tools
- glass     : Liquid Glass (macOS/iOS 26) crystal-clear frosted prism instruments
- skeuo     : Skeuomorphism — real wooden ruler, chrome/mahogany jeweler lens, machined steel protractor
- cyberpunk : Night-City tactical HUD — chamfered neon caliper, octagonal Kiroshi optic, azimuth radar
- steampunk : Victorian clockwork — riveted solid brass scale, gear-collared monocle, brass astrolabe

Zero idle RAM/CPU overhead: lazy-imported on demand, 0 timers when closed.
"""

from __future__ import annotations

import ctypes
import math
from typing import Optional

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .icons import _draw_gear
from .theme import ThemeTokens, build_menu_qss, get_theme_tokens


def _center_on_primary(widget: QWidget) -> None:
    screen = QApplication.primaryScreen()
    if screen is not None:
        sg = screen.availableGeometry()
        widget.move(sg.center().x() - widget.width() // 2, sg.center().y() - widget.height() // 2)


def _nudge_step(event: QKeyEvent) -> int:
    return 10 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 1


def _chamfer_rect_path(r: QRectF, cut: float = 12.0) -> QPainterPath:
    c = min(cut, r.width() * 0.25, r.height() * 0.25)
    path = QPainterPath()
    path.moveTo(r.left() + c, r.top())
    path.lineTo(r.right() - c, r.top())
    path.lineTo(r.right(), r.top() + c)
    path.lineTo(r.right(), r.bottom() - c)
    path.lineTo(r.right() - c, r.bottom())
    path.lineTo(r.left() + c, r.bottom())
    path.lineTo(r.left(), r.bottom() - c)
    path.lineTo(r.left(), r.top() + c)
    path.closeSubpath()
    return path


def _octagon_path(center: QPointF, r: float) -> QPainterPath:
    path = QPainterPath()
    for i in range(8):
        ang = math.radians(i * 45.0 + 22.5)
        pt = QPointF(center.x() + math.cos(ang) * r, center.y() + math.sin(ang) * r)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


class FloatingRulerWindow(QWidget):
    """Style-transformed translucent screen ruler (Modern / Liquid Glass / Wooden Skeuo / Cyber HUD / Brass Steampunk)."""

    closed = Signal(object)

    def __init__(self, tokens: Optional[ThemeTokens] = None) -> None:
        super().__init__(None)
        self._tokens = tokens or get_theme_tokens()
        self._vertical = False
        self._opacity = max(0.35, min(1.0, self._tokens.tool_opacity / 100.0))
        self._dragging = False
        self._resizing_edge: Optional[str] = None
        self._drag_offset = QPoint()
        self._hover_pos = QPoint(-1, -1)
        self._mark_pos: Optional[int] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setWindowOpacity(self._opacity)
        self.resize(700, 88)
        _center_on_primary(self)

    def _toggle_orientation(self) -> None:
        c = self.geometry().center()
        self._vertical = not self._vertical
        self._mark_pos = None
        self.resize(self.height(), self.width())
        self.move(c.x() - self.width() // 2, c.y() - self.height() // 2)
        self.update()

    def _edge_hit(self, pos: QPoint) -> Optional[str]:
        margin = 10
        if not self._vertical:
            if pos.x() <= margin:
                return "left"
            if pos.x() >= self.width() - margin:
                return "right"
        else:
            if pos.y() <= margin:
                return "top"
            if pos.y() >= self.height() - margin:
                return "bottom"
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self.close()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            edge = self._edge_hit(pos)
            if edge:
                self._resizing_edge = edge
                self._drag_offset = event.globalPosition().toPoint()
            else:
                self._dragging = True
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            axis_val = pos.y() if self._vertical else pos.x()
            self._mark_pos = None if self._mark_pos == axis_val else axis_val
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_pos = event.position().toPoint()
        gpos = event.globalPosition().toPoint()
        if self._resizing_edge:
            g = self.geometry()
            if self._resizing_edge == "right":
                self.resize(max(180, gpos.x() - g.left()), g.height())
            elif self._resizing_edge == "left":
                new_w = max(180, g.right() - gpos.x() + 1)
                self.setGeometry(g.right() - new_w + 1, g.top(), new_w, g.height())
            elif self._resizing_edge == "bottom":
                self.resize(g.width(), max(180, gpos.y() - g.top()))
            elif self._resizing_edge == "top":
                new_h = max(180, g.bottom() - gpos.y() + 1)
                self.setGeometry(g.left(), g.bottom() - new_h + 1, g.width(), new_h)
            self.update()
            return
        if self._dragging:
            self.move(gpos - self._drag_offset)
            self.update()
            return

        edge = self._edge_hit(self._hover_pos)
        if edge in ("left", "right"):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in ("top", "bottom"):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._dragging = False
        self._resizing_edge = None

    def leaveEvent(self, event) -> None:
        self._hover_pos = QPoint(-1, -1)
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        step = 0.07 if event.angleDelta().y() > 0 else -0.07
        self._opacity = max(0.25, min(1.0, self._opacity + step))
        self.setWindowOpacity(self._opacity)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        step = _nudge_step(event)
        if k == Qt.Key.Key_Escape:
            self.close()
        elif k == Qt.Key.Key_Space:
            self._toggle_orientation()
        elif k == Qt.Key.Key_M:
            if not self._vertical and self._hover_pos.x() >= 0:
                self._mark_pos = self._hover_pos.x()
            elif self._vertical and self._hover_pos.y() >= 0:
                self._mark_pos = self._hover_pos.y()
            else:
                self._mark_pos = None
            self.update()
        elif k == Qt.Key.Key_C:
            self._mark_pos = None
            self.update()
        elif k == Qt.Key.Key_Left:
            self.move(self.x() - step, self.y())
            self.update()
        elif k == Qt.Key.Key_Right:
            self.move(self.x() + step, self.y())
            self.update()
        elif k == Qt.Key.Key_Up:
            self.move(self.x(), self.y() - step)
            self.update()
        elif k == Qt.Key.Key_Down:
            self.move(self.x(), self.y() + step)
            self.update()

    def _show_menu(self, gpos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(build_menu_qss(self._tokens))
        act_rot = QAction("Повернуть: Гориз. ↔ Верт. (Space)", menu)
        act_rot.triggered.connect(self._toggle_orientation)
        menu.addAction(act_rot)
        act_clr = QAction("Сбросить метку замера (C)", menu)
        act_clr.triggered.connect(lambda: (setattr(self, "_mark_pos", None), self.update()))
        menu.addAction(act_clr)
        menu.addSeparator()
        act_close = QAction("Закрыть (Esc / СКМ)", menu)
        act_close.triggered.connect(self.close)
        menu.addAction(act_close)
        menu.exec(gpos)

    def _paint_body(self, p: QPainter, r: QRectF) -> tuple[QColor, QColor, QColor, QColor, str]:
        """Paint the style-specific ruler chassis; return (tick_major, tick_minor, text_col, hairline_col, font_name)."""
        st = self._tokens.style
        acc = QColor(self._tokens.accent)

        if st == "skeuo":
            # Authentic honey-oak carpenter's wooden ruler with subtle grain & brass end-caps!
            wood = QLinearGradient(r.topLeft(), r.bottomLeft() if not self._vertical else r.topRight())
            wood.setColorAt(0.0, QColor("#EBC48A"))
            wood.setColorAt(0.25, QColor("#D5A15D"))
            wood.setColorAt(0.75, QColor("#BE8640"))
            wood.setColorAt(1.0, QColor("#986327"))
            p.setPen(QPen(QColor("#5C3712"), 2.0))
            p.setBrush(QBrush(wood))
            p.drawRoundedRect(r, 4.0, 4.0)

            # Subtle organic woodgrain streaks
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(r.adjusted(1, 1, -1, -1), 3.0, 3.0)
            p.setClipPath(clip)
            p.setPen(QPen(QColor(110, 62, 18, 38), 1.0))
            if not self._vertical:
                for gy in range(8, int(r.height()), 7):
                    p.drawLine(QPointF(r.left(), gy), QPointF(r.right(), gy + (gy % 3 - 1) * 2))
                # Brass end plates with tiny screws
                for bx in (r.left() + 1, r.right() - 15):
                    bg = QLinearGradient(QPointF(bx, r.top()), QPointF(bx, r.bottom()))
                    bg.setColorAt(0.0, QColor("#FCE3A6"))
                    bg.setColorAt(0.5, QColor("#C6832B"))
                    bg.setColorAt(1.0, QColor("#7C4A12"))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QBrush(bg))
                    p.drawRect(QRectF(bx, r.top() + 1, 14, r.height() - 2))
                    p.setBrush(QColor("#5C3712"))
                    p.drawEllipse(QPointF(bx + 7, r.center().y()), 2.4, 2.4)
            else:
                for gx in range(8, int(r.width()), 7):
                    p.drawLine(QPointF(gx, r.top()), QPointF(gx + (gx % 3 - 1) * 2, r.bottom()))
            p.restore()
            # Top beveled light highlight
            p.setPen(QPen(QColor(255, 245, 220, 140), 1.2))
            p.drawLine(QPointF(r.left() + 3, r.top() + 1.5), QPointF(r.right() - 3, r.top() + 1.5))
            return QColor("#2D1808"), QColor("#5A3412"), QColor("#2D1808"), QColor("#DC2626"), "Georgia"

        if st == "glass":
            # macOS/iOS 26 Liquid Glass translucent crystal prism bar
            gl = QLinearGradient(r.topLeft(), r.bottomLeft() if not self._vertical else r.topRight())
            gl.setColorAt(0.0, QColor(255, 255, 255, 95))
            gl.setColorAt(0.28, QColor(210, 230, 255, 48))
            gl.setColorAt(0.72, QColor(22, 34, 58, 128))
            gl.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 88))
            p.setPen(QPen(QColor(255, 255, 255, 195), 1.6))
            p.setBrush(QBrush(gl))
            p.drawRoundedRect(r, 14.0, 14.0)

            # Prismatic specular liquid reflection streak along upper half
            p.setPen(Qt.PenStyle.NoPen)
            caustic = QLinearGradient(r.topLeft(), r.topRight())
            caustic.setColorAt(0.0, QColor(56, 189, 248, 42))
            caustic.setColorAt(0.5, QColor(255, 255, 255, 78))
            caustic.setColorAt(1.0, QColor(192, 132, 252, 42))
            p.setBrush(QBrush(caustic))
            if not self._vertical:
                p.drawRoundedRect(QRectF(r.left() + 6, r.top() + 3, r.width() - 12, r.height() * 0.34), 8.0, 8.0)
            else:
                p.drawRoundedRect(QRectF(r.left() + 3, r.top() + 6, r.width() * 0.34, r.height() - 12), 8.0, 8.0)
            return QColor("#FFFFFF"), QColor(255, 255, 255, 155), QColor("#FFFFFF"), QColor("#38BDF8"), "Segoe UI"

        if st == "cyberpunk":
            # Chamfered Night-City Tactical HUD Caliper!
            path = _chamfer_rect_path(r, 14.0)
            p.setPen(QPen(acc, 1.8))
            p.setBrush(QColor(6, 8, 20, 224))
            p.drawPath(path)

            # Subtle cyan scanlines + yellow hazard corner bars
            p.save()
            p.setClipPath(path)
            p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 28), 1.0))
            for sy in range(4, int(r.height()), 4):
                p.drawLine(QPointF(r.left(), sy), QPointF(r.right(), sy))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCEE0A"))
            if not self._vertical:
                p.drawRect(QRectF(r.left() + 18, r.top() + 1, 44, 3.5))
                p.drawRect(QRectF(r.right() - 62, r.bottom() - 4.5, 44, 3.5))
            else:
                p.drawRect(QRectF(r.left() + 1, r.top() + 18, 3.5, 44))
            p.restore()
            return QColor("#FCEE0A"), QColor("#00F0FF"), QColor("#FCEE0A"), QColor("#FF0055"), "Consolas"

        if st == "steampunk":
            # Victorian riveted solid burnished brass drafting scale with corner clockwork gears!
            br = QLinearGradient(r.topLeft(), r.bottomLeft() if not self._vertical else r.topRight())
            br.setColorAt(0.0, QColor("#E2B362"))
            br.setColorAt(0.22, QColor("#9C6422"))
            br.setColorAt(0.55, QColor("#573512"))
            br.setColorAt(0.85, QColor("#38210B"))
            br.setColorAt(1.0, QColor("#B97E32"))
            p.setPen(QPen(QColor("#FCE3A6"), 1.8))
            p.setBrush(QBrush(br))
            p.drawRoundedRect(r, 5.0, 5.0)
            p.setPen(QPen(QColor("#2E1807"), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 3.0, 3.0)

            # Decorative engraved corner gears & copper rivets
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(r.adjusted(2, 2, -2, -2), 4.0, 4.0)
            p.setClipPath(clip)
            p.setPen(QPen(QColor(252, 227, 166, 90), 1.0))
            p.setBrush(QColor(180, 115, 38, 70))
            if not self._vertical:
                _draw_gear(p, QPointF(r.left() + 20, r.center().y()), 16, 12, 8)
                _draw_gear(p, QPointF(r.right() - 20, r.center().y()), 16, 12, 8)
            else:
                _draw_gear(p, QPointF(r.center().x(), r.top() + 20), 16, 12, 8)
                _draw_gear(p, QPointF(r.center().x(), r.bottom() - 20), 16, 12, 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCE3A6"))
            for rx, ry in ((r.left() + 8, r.top() + 8), (r.right() - 8, r.top() + 8), (r.left() + 8, r.bottom() - 8), (r.right() - 8, r.bottom() - 8)):
                p.drawEllipse(QPointF(rx, ry), 2.2, 2.2)
            p.restore()
            return QColor("#FCE3A6"), QColor("#D99B43"), QColor("#FFF4D6"), QColor("#FF5722"), "Georgia"

        # Default: Modern Dark
        br_r, br_g, br_b = self._tokens.toolbar_bg_rgba
        p.setPen(QPen(acc, 1.5))
        p.setBrush(QColor(br_r, br_g, br_b, 195))
        p.drawRoundedRect(r, 8.0, 8.0)
        return QColor("#F1F5F9"), QColor("#94A3B8"), QColor("#C7D2FE"), QColor("#F43F5E"), "Consolas"

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        tick_maj, tick_min, text_col, hair_col, font_name = self._paint_body(p, r)

        dpr = float(self.devicePixelRatioF())
        gx = int(round(self.x() * dpr))
        gy = int(round(self.y() * dpr))
        p.setFont(QFont(font_name, 8, QFont.Weight.Bold))

        if not self._vertical:
            length = self.width()
            h = self.height()
            for x in range(12, length - 12, 2):
                if x % 50 == 0:
                    th = 18
                    p.setPen(QPen(tick_maj, 1.4))
                elif x % 10 == 0:
                    th = 11
                    p.setPen(QPen(tick_min, 1.0))
                else:
                    th = 5
                    p.setPen(QPen(QColor(tick_min.red(), tick_min.green(), tick_min.blue(), 110), 0.9))
                p.drawLine(x, 2, x, 2 + th)
                p.drawLine(x, h - 2, x, h - 2 - int(th * 0.65))
                if x % 50 == 0 and 20 < x < length - 30:
                    p.setPen(tick_maj)
                    p.drawText(x - 14, 30, str(int(round(x * dpr))))

            if self._mark_pos is not None and 0 <= self._mark_pos <= length:
                p.setPen(QPen(QColor("#38BDF8"), 1.8))
                p.drawLine(self._mark_pos, 2, self._mark_pos, h - 2)

            prefix = "[CALIPER] " if self._tokens.style == "cyberpunk" else ""
            info_parts = [f"{prefix}X:{gx} Y:{gy}", f"L:{int(round(length * dpr))} px"]
            if 0 <= self._hover_pos.x() <= length:
                hx = self._hover_pos.x()
                p.setPen(QPen(hair_col, 1.8))
                p.drawLine(hx, 2, hx, h - 2)
                cur_px = int(round(hx * dpr))
                info_parts.append(f"● {cur_px} px")
                if self._mark_pos is not None:
                    info_parts.append(f"Δ {int(round((hx - self._mark_pos) * dpr)):+d} px")
            else:
                info_parts.append("Space: поворот • 2×клик: Δ")

            p.setPen(text_col)
            p.drawText(QRectF(28, h / 2 - 4, length - 56, 20), Qt.AlignmentFlag.AlignCenter, "   •   ".join(info_parts))
        else:
            length = self.height()
            w = self.width()
            for y in range(12, length - 12, 2):
                if y % 50 == 0:
                    tw = 18
                    p.setPen(QPen(tick_maj, 1.4))
                elif y % 10 == 0:
                    tw = 11
                    p.setPen(QPen(tick_min, 1.0))
                else:
                    tw = 5
                    p.setPen(QPen(QColor(tick_min.red(), tick_min.green(), tick_min.blue(), 110), 0.9))
                p.drawLine(2, y, 2 + tw, y)
                p.drawLine(w - 2, y, w - 2 - int(tw * 0.65), y)
                if y % 50 == 0 and 20 < y < length - 20:
                    p.setPen(tick_maj)
                    p.drawText(23, y + 4, str(int(round(y * dpr))))

            if self._mark_pos is not None and 0 <= self._mark_pos <= length:
                p.setPen(QPen(QColor("#38BDF8"), 1.8))
                p.drawLine(2, self._mark_pos, w - 2, self._mark_pos)

            if 0 <= self._hover_pos.y() <= length:
                hy = self._hover_pos.y()
                p.setPen(QPen(hair_col, 1.8))
                p.drawLine(2, hy, w - 2, hy)
                cur_px = int(round(hy * dpr))
                lbl = f"{cur_px}"
                if self._mark_pos is not None:
                    lbl += f" ({int(round((hy - self._mark_pos) * dpr)):+d})"
                p.setPen(text_col)
                p.drawText(QRectF(22, max(8, hy - 18), w - 26, 16), Qt.AlignmentFlag.AlignLeft, lbl)

            p.setPen(text_col)
            p.drawText(QRectF(4, length - 24, w - 8, 16), Qt.AlignmentFlag.AlignCenter, f"{int(round(length * dpr))}px")

        p.end()

    def closeEvent(self, event) -> None:
        self.closed.emit(self)
        super().closeEvent(event)


class FloatingMagnifierWindow(QWidget):
    """Style-transformed screen magnifier:
    - modern    : Sleek titanium/accent optical lens
    - glass     : Frameless prismatic Liquid-Glass crystal magnifier
    - skeuo     : Polished chrome & carved mahogany detective magnifying glass
    - cyberpunk : Octagonal Kiroshi Cyber-Optic HUD scanner with CRT scanlines
    - steampunk : Victorian brass gear-collared monocle with copper rivets & steam handle
    """

    closed = Signal(object)
    ZOOM_LEVELS = [2, 3, 4, 6, 8, 12, 16]

    def __init__(self, tokens: Optional[ThemeTokens] = None) -> None:
        super().__init__(None)
        self._tokens = tokens or get_theme_tokens()
        self._lens_radius = 106
        self._zoom_idx = 2  # default 4x
        self._smooth_mode = False
        self._show_grid = True
        self._dragging = False
        self._drag_offset = QPoint()
        self._captured_patch = QImage()
        self._center_hex = "#000000"
        self._copied_flash = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._sync_size()
        _center_on_primary(self)

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._grab_under_lens)

    @property
    def zoom(self) -> int:
        return self.ZOOM_LEVELS[self._zoom_idx]

    def _sync_size(self) -> None:
        old_lens_global = self.mapToGlobal(self._lens_center().toPoint()) if self.isVisible() else None
        r = self._lens_radius
        handle_ext = int(r * 0.78)
        w = r * 2 + 34 + handle_ext
        h = r * 2 + 38 + handle_ext
        self.resize(w, h)
        if old_lens_global is not None:
            new_c = self._lens_center().toPoint()
            self.move(old_lens_global - new_c)

    def _lens_center(self) -> QPointF:
        r = float(self._lens_radius)
        return QPointF(r + 18.0, r + 18.0)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        try:
            WDA_EXCLUDEFROMCAPTURE = 0x00000011
            ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)
        except Exception:
            pass
        self._grab_under_lens()
        self._timer.start()

    def _grab_under_lens(self) -> None:
        lens_global = self.mapToGlobal(self._lens_center().toPoint())
        screen = QGuiApplication.screenAt(lens_global) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        sg = screen.geometry()
        diam_log = self._lens_radius * 2
        src_log = max(8, int(round(diam_log / self.zoom)))
        half_src = src_log // 2
        rel_x = (lens_global.x() - sg.x()) - half_src
        rel_y = (lens_global.y() - sg.y()) - half_src
        pm: QPixmap = screen.grabWindow(0, rel_x, rel_y, src_log, src_log)
        if pm.isNull():
            return
        img = pm.toImage()
        self._captured_patch = img
        if not img.isNull():
            self._center_hex = QColor(img.pixel(img.width() // 2, img.height() // 2)).name().upper()
        self.update()

    def _set_zoom_level(self, zoom_val: int) -> None:
        if zoom_val in self.ZOOM_LEVELS:
            self._zoom_idx = self.ZOOM_LEVELS.index(zoom_val)
            self._grab_under_lens()

    def _step_zoom(self, delta: int) -> None:
        new_idx = max(0, min(len(self.ZOOM_LEVELS) - 1, self._zoom_idx + delta))
        if new_idx != self._zoom_idx:
            self._zoom_idx = new_idx
            self._grab_under_lens()

    def _copy_hex(self) -> None:
        QApplication.clipboard().setText(self._center_hex)
        self._copied_flash = True
        self.update()
        QTimer.singleShot(900, self._clear_copied_flash)

    def _clear_copied_flash(self) -> None:
        self._copied_flash = False
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self.close()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            self._grab_under_lens()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._copy_hex()

    def wheelEvent(self, event: QWheelEvent) -> None:
        step = 1 if event.angleDelta().y() > 0 else -1
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._lens_radius = max(76, min(180, self._lens_radius + step * 10))
            self._sync_size()
            self._grab_under_lens()
        else:
            self._step_zoom(step)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        step = _nudge_step(event)
        if k == Qt.Key.Key_Escape:
            self.close()
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._step_zoom(1)
        elif k == Qt.Key.Key_Minus:
            self._step_zoom(-1)
        elif k == Qt.Key.Key_Space:
            self._smooth_mode = not self._smooth_mode
            self.update()
        elif k == Qt.Key.Key_G:
            self._show_grid = not self._show_grid
            self.update()
        elif k == Qt.Key.Key_C:
            self._copy_hex()
        elif Qt.Key.Key_1 <= k <= Qt.Key.Key_7:
            self._zoom_idx = k - Qt.Key.Key_1
            self._grab_under_lens()
        elif k == Qt.Key.Key_Left:
            self.move(self.x() - step, self.y())
            self._grab_under_lens()
        elif k == Qt.Key.Key_Right:
            self.move(self.x() + step, self.y())
            self._grab_under_lens()
        elif k == Qt.Key.Key_Up:
            self.move(self.x(), self.y() - step)
            self._grab_under_lens()
        elif k == Qt.Key.Key_Down:
            self.move(self.x(), self.y() + step)
            self._grab_under_lens()

    def _show_menu(self, gpos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(build_menu_qss(self._tokens))
        zoom_menu = menu.addMenu(f"Масштаб ({self.zoom}×)")
        zoom_menu.setStyleSheet(build_menu_qss(self._tokens))
        for z in self.ZOOM_LEVELS:
            act = QAction(f"{z}×", zoom_menu)
            act.setCheckable(True)
            act.setChecked(z == self.zoom)
            act.triggered.connect(lambda checked=False, val=z: self._set_zoom_level(val))
            zoom_menu.addAction(act)

        act_smooth = QAction(
            "Режим: Сглаживание (Space)" if not self._smooth_mode else "Режим: Чёткие пиксели (Space)",
            menu,
        )
        act_smooth.triggered.connect(lambda: (setattr(self, "_smooth_mode", not self._smooth_mode), self.update()))
        menu.addAction(act_smooth)

        act_grid = QAction("Сетка пикселей (G)", menu)
        act_grid.setCheckable(True)
        act_grid.setChecked(self._show_grid)
        act_grid.triggered.connect(lambda: (setattr(self, "_show_grid", not self._show_grid), self.update()))
        menu.addAction(act_grid)

        act_hex = QAction(f"Копировать цвет {self._center_hex} (C)", menu)
        act_hex.triggered.connect(self._copy_hex)
        menu.addAction(act_hex)
        menu.addSeparator()
        act_close = QAction("Закрыть (Esc / СКМ)", menu)
        act_close.triggered.connect(self.close)
        menu.addAction(act_close)
        menu.exec(gpos)

    def _paint_handle(self, p: QPainter, c: QPointF, r: float, st: str, acc: QColor) -> None:
        p.save()
        p.translate(c)
        p.rotate(45.0)
        handle_len = max(62.0, r * 0.74)

        if st == "skeuo":
            # Turned dark mahogany wooden handle with polished chrome collar & pommel!
            neck = QRectF(r - 2.0, -8.5, 20.0, 17.0)
            cg = QLinearGradient(neck.topLeft(), neck.bottomLeft())
            cg.setColorAt(0.0, QColor("#FFFFFF"))
            cg.setColorAt(0.45, QColor("#94A3B8"))
            cg.setColorAt(1.0, QColor("#334155"))
            p.setPen(QPen(QColor("#1E293B"), 0.9))
            p.setBrush(QBrush(cg))
            p.drawRoundedRect(neck, 3.0, 3.0)

            hrect = QRectF(r + 15.0, -12.5, handle_len, 25.0)
            wg = QLinearGradient(hrect.topLeft(), hrect.bottomLeft())
            wg.setColorAt(0.0, QColor("#8B4C24"))
            wg.setColorAt(0.32, QColor("#5C2B10"))
            wg.setColorAt(0.75, QColor("#3A1908"))
            wg.setColorAt(1.0, QColor("#1E0C04"))
            p.setPen(QPen(QColor("#240E04"), 1.3))
            p.setBrush(QBrush(wg))
            p.drawRoundedRect(hrect, 12.0, 12.0)
            # Glossy varnish wood highlight
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 225, 190, 55))
            p.drawRoundedRect(QRectF(r + 22.0, -8.5, handle_len - 16.0, 4.5), 2.2, 2.2)
            # Chrome end pommel
            p.setBrush(QBrush(cg))
            p.drawEllipse(QPointF(r + 15.0 + handle_len - 5.0, 0.0), 8.5, 10.5)

        elif st == "glass":
            # Translucent crystal-glass tube handle with internal light caustic
            hrect = QRectF(r + 4.0, -10.5, handle_len + 8.0, 21.0)
            gg = QLinearGradient(hrect.topLeft(), hrect.bottomLeft())
            gg.setColorAt(0.0, QColor(255, 255, 255, 145))
            gg.setColorAt(0.45, QColor(210, 235, 255, 55))
            gg.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 110))
            p.setPen(QPen(QColor(255, 255, 255, 200), 1.4))
            p.setBrush(QBrush(gg))
            p.drawRoundedRect(hrect, 10.5, 10.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 120))
            p.drawRoundedRect(QRectF(r + 12.0, -6.5, handle_len - 8.0, 3.8), 2.0, 2.0)

        elif st == "cyberpunk":
            # Angular chamfered tactical cyber-grip with glowing yellow/cyan circuit trace
            hrect = QRectF(r + 2.0, -11.0, handle_len + 10.0, 22.0)
            hp = _chamfer_rect_path(hrect, 6.0)
            p.setPen(QPen(acc, 1.8))
            p.setBrush(QColor("#070914"))
            p.drawPath(hp)
            p.setPen(QPen(QColor("#FCEE0A"), 2.0))
            p.drawLine(QPointF(r + 12.0, 0.0), QPointF(r + handle_len - 2.0, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FF0055"))
            p.drawRect(QRectF(r + 20.0, -6.0, 10.0, 3.0))
            p.drawRect(QRectF(r + 36.0, 3.0, 14.0, 3.0))

        elif st == "steampunk":
            # Ornate copper & brass steam-cylinder handle with riveted pressure rings!
            neck = QRectF(r + 2.0, -9.0, 16.0, 18.0)
            bg = QLinearGradient(neck.topLeft(), neck.bottomLeft())
            bg.setColorAt(0.0, QColor("#FCE3A6"))
            bg.setColorAt(0.5, QColor("#C6832B"))
            bg.setColorAt(1.0, QColor("#5C300A"))
            p.setPen(QPen(QColor("#3D1E06"), 1.0))
            p.setBrush(QBrush(bg))
            p.drawRoundedRect(neck, 3.0, 3.0)

            hrect = QRectF(r + 16.0, -12.0, handle_len, 24.0)
            cg = QLinearGradient(hrect.topLeft(), hrect.bottomLeft())
            cg.setColorAt(0.0, QColor("#8F4E27"))
            cg.setColorAt(0.45, QColor("#4A2511"))
            cg.setColorAt(1.0, QColor("#210E05"))
            p.setPen(QPen(QColor("#E5B45C"), 1.4))
            p.setBrush(QBrush(cg))
            p.drawRoundedRect(hrect, 6.0, 6.0)
            # Brass pressure bands & rivets along handle
            p.setBrush(QBrush(bg))
            for bx in (r + 26.0, r + 48.0, r + handle_len + 2.0):
                p.drawRect(QRectF(bx, -12.5, 6.0, 25.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCE3A6"))
            p.drawEllipse(QPointF(r + 40.0, 0.0), 2.5, 2.5)
            p.drawEllipse(QPointF(r + 62.0, 0.0), 2.5, 2.5)

        else:
            # Modern Dark
            neck_rect = QRectF(r - 2.0, -7.5, 18.0, 15.0)
            neck_grad = QLinearGradient(neck_rect.topLeft(), neck_rect.bottomLeft())
            neck_grad.setColorAt(0.0, QColor("#CBD5E1"))
            neck_grad.setColorAt(0.5, QColor("#64748B"))
            neck_grad.setColorAt(1.0, QColor("#334155"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(neck_grad))
            p.drawRoundedRect(neck_rect, 3.0, 3.0)

            handle_rect = QRectF(r + 12.0, -11.0, handle_len, 22.0)
            h_grad = QLinearGradient(handle_rect.topLeft(), handle_rect.bottomLeft())
            h_grad.setColorAt(0.0, QColor("#334155"))
            h_grad.setColorAt(0.35, QColor("#1E293B"))
            h_grad.setColorAt(1.0, QColor("#0B0F19"))
            p.setPen(QPen(acc, 1.2))
            p.setBrush(QBrush(h_grad))
            p.drawRoundedRect(handle_rect, 11.0, 11.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(acc)
            p.drawRoundedRect(QRectF(r + 19.0, -10.0, 5.0, 20.0), 2.5, 2.5)

        p.restore()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        st = self._tokens.style
        acc = QColor(self._tokens.accent)
        c = self._lens_center()
        r = float(self._lens_radius)
        lens_rect = QRectF(c.x() - r, c.y() - r, r * 2, r * 2)

        # 1. Style-specific handle
        self._paint_handle(p, c, r, st, acc)

        # 2. Steampunk protruding brass clockwork gear teeth behind bezel!
        if st == "steampunk":
            brass = QLinearGradient(lens_rect.topLeft(), lens_rect.bottomRight())
            brass.setColorAt(0.0, QColor("#FCE3A6"))
            brass.setColorAt(0.5, QColor("#B87624"))
            brass.setColorAt(1.0, QColor("#5A300A"))
            p.setPen(QPen(QColor("#3B1F06"), 1.2))
            p.setBrush(QBrush(brass))
            _draw_gear(p, c, r + 14.0, r + 5.5, teeth=20)
        elif st != "cyberpunk":
            # Soft shadow behind circular lens
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 95))
            p.drawEllipse(c + QPointF(0, 4.0), r + 6.5, r + 6.5)

        # 3. Magnified live image clipped inside optical shape (OCTAGON for Cyberpunk, CIRCLE for others!)
        p.save()
        clip = _octagon_path(c, r) if st == "cyberpunk" else QPainterPath()
        if st != "cyberpunk":
            clip.addEllipse(lens_rect)
        p.setClipPath(clip)

        p.fillRect(lens_rect, QColor("#0B0F19"))
        if not self._captured_patch.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self._smooth_mode)
            p.drawImage(lens_rect, self._captured_patch)

            if self._show_grid and self.zoom >= 6 and self._captured_patch.width() > 0:
                cell = (r * 2.0) / self._captured_patch.width()
                if cell >= 5.0:
                    gcol = QColor(0, 240, 255, 45) if st == "cyberpunk" else QColor(255, 255, 255, 36)
                    p.setPen(QPen(gcol, 0.7))
                    x = lens_rect.left()
                    while x <= lens_rect.right():
                        p.drawLine(QPointF(x, lens_rect.top()), QPointF(x, lens_rect.bottom()))
                        x += cell
                    y = lens_rect.top()
                    while y <= lens_rect.bottom():
                        p.drawLine(QPointF(lens_rect.left(), y), QPointF(lens_rect.right(), y))
                        y += cell

        # Style-specific optic overlays inside lens
        if st == "cyberpunk":
            # Subtle CRT green/cyan scanlines + Kiroshi targeting diamond
            p.setPen(QPen(QColor(0, 240, 255, 26), 1.0))
            for sy in range(int(lens_rect.top()), int(lens_rect.bottom()), 4):
                p.drawLine(QPointF(lens_rect.left(), sy), QPointF(lens_rect.right(), sy))
            p.setPen(QPen(QColor("#FCEE0A"), 1.3))
            p.drawLine(QPointF(c.x() - 18, c.y()), QPointF(c.x() - 5, c.y()))
            p.drawLine(QPointF(c.x() + 5, c.y()), QPointF(c.x() + 18, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 18), QPointF(c.x(), c.y() - 5))
            p.drawLine(QPointF(c.x(), c.y() + 5), QPointF(c.x(), c.y() + 18))
            p.drawRect(QRectF(c.x() - 5, c.y() - 5, 10, 10))
        else:
            # Crosshair + optical glass sheen
            ch_col = QColor("#FCE3A6") if st == "steampunk" else QColor(acc.red(), acc.green(), acc.blue(), 185)
            p.setPen(QPen(ch_col, 1.1))
            p.drawLine(QPointF(c.x() - 10, c.y()), QPointF(c.x() - 3, c.y()))
            p.drawLine(QPointF(c.x() + 3, c.y()), QPointF(c.x() + 10, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 10), QPointF(c.x(), c.y() - 3))
            p.drawLine(QPointF(c.x(), c.y() + 3), QPointF(c.x(), c.y() + 10))

            sheen = QLinearGradient(QPointF(c.x() - r, c.y() - r), QPointF(c.x(), c.y()))
            sheen.setColorAt(0.0, QColor(255, 255, 255, 115 if st == "glass" else 58))
            sheen.setColorAt(0.55, QColor(255, 255, 255, 24 if st == "glass" else 10))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(sheen))
            p.drawEllipse(QRectF(c.x() - r * 0.88, c.y() - r * 0.90, r * 1.45, r * 0.95))
        p.restore()

        # 4. Style-specific Bezel Frame
        if st == "cyberpunk":
            # Double octagonal neon Kiroshi HUD ring
            p.setPen(QPen(acc, 3.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(_octagon_path(c, r + 1.5))
            p.setPen(QPen(QColor("#FCEE0A"), 1.5, Qt.PenStyle.DashLine))
            p.drawPath(_octagon_path(c, r + 8.0))
        elif st == "glass":
            # Prismatic rainbow crystal glass dispersion rim!
            prism = QConicalGradient(c, 45.0)
            prism.setColorAt(0.0, QColor(255, 255, 255, 235))
            prism.setColorAt(0.25, QColor(56, 189, 248, 210))
            prism.setColorAt(0.5, QColor(255, 255, 255, 245))
            prism.setColorAt(0.75, QColor(192, 132, 252, 210))
            prism.setColorAt(1.0, QColor(255, 255, 255, 235))
            p.setPen(QPen(QBrush(prism), 5.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r + 2.0, r + 2.0)
        elif st == "skeuo":
            # Real multi-stop polished chrome & steel bezel!
            chrome = QLinearGradient(QPointF(c.x() - r, c.y() - r), QPointF(c.x() + r, c.y() + r))
            chrome.setColorAt(0.0, QColor("#FFFFFF"))
            chrome.setColorAt(0.25, QColor("#94A3B8"))
            chrome.setColorAt(0.5, QColor("#F8FAFC"))
            chrome.setColorAt(0.75, QColor("#475569"))
            chrome.setColorAt(1.0, QColor("#E2E8F0"))
            p.setPen(QPen(QBrush(chrome), 7.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r + 2.5, r + 2.5)
            p.setPen(QPen(QColor("#1E293B"), 1.2))
            p.drawEllipse(c, r + 6.0, r + 6.0)
        elif st == "steampunk":
            # Heavy sculpted antique brass ring + 8 hammered copper rivets!
            brass_rim = QLinearGradient(QPointF(c.x() - r, c.y() - r), QPointF(c.x() + r, c.y() + r))
            brass_rim.setColorAt(0.0, QColor("#FCE3A6"))
            brass_rim.setColorAt(0.45, QColor("#C6832B"))
            brass_rim.setColorAt(1.0, QColor("#5C300A"))
            p.setPen(QPen(QBrush(brass_rim), 7.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r + 2.5, r + 2.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FCE3A6"))
            for i in range(8):
                a = i * math.pi / 4.0
                p.drawEllipse(QPointF(c.x() + math.cos(a) * (r + 2.5), c.y() + math.sin(a) * (r + 2.5)), 2.2, 2.2)
        else:
            rim_grad = QLinearGradient(QPointF(c.x() - r, c.y() - r), QPointF(c.x() + r, c.y() + r))
            rim_grad.setColorAt(0.0, QColor("#E2E8F0"))
            rim_grad.setColorAt(0.45, acc)
            rim_grad.setColorAt(1.0, QColor("#1E293B"))
            p.setPen(QPen(QBrush(rim_grad), 5.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r + 2.0, r + 2.0)

        # 5. Bottom Zoom + HEX Readout Badge
        tag = f"OPTIC {self.zoom}×" if st == "cyberpunk" else f"{self.zoom}×"
        pill_text = f"{tag} • {'✓' if self._copied_flash else self._center_hex}"
        pill = QRectF(c.x() - 68, c.y() + r - 12, 136, 25)
        p.setPen(QPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#E5B45C") if st == "steampunk" else acc), 1.4))
        p.setBrush(QColor(26, 17, 11, 240) if st == "steampunk" else QColor(12, 16, 28, 240))
        if st == "cyberpunk":
            p.drawPath(_chamfer_rect_path(pill, 6.0))
        else:
            p.drawRoundedRect(pill, 12.0, 12.0)

        p.setPen(QPen(QColor(255, 255, 255, 165), 1.0))
        p.setBrush(QColor(self._center_hex))
        p.drawEllipse(QPointF(pill.left() + 13, pill.center().y()), 5.0, 5.0)
        p.setFont(QFont(self._tokens.font_family if st == "steampunk" else "Consolas", 8, QFont.Weight.Bold))
        p.setPen(QColor("#34D399") if self._copied_flash else (QColor("#FCE3A6") if st == "steampunk" else QColor("#F8FAFC")))
        p.drawText(QRectF(pill.left() + 21, pill.top(), pill.width() - 25, pill.height()), Qt.AlignmentFlag.AlignCenter, pill_text)
        p.end()

    def closeEvent(self, event) -> None:
        self._timer.stop()
        self._captured_patch = QImage()
        self.closed.emit(self)
        super().closeEvent(event)


class FloatingProtractorWindow(QWidget):
    """Style-transformed translucent 360°/180° protractor:
    - modern    : Clean dark translucent dial
    - glass     : Crystal-clear acrylic/glass school protractor with luminous white ticks
    - skeuo     : Machined brushed-steel machinist protractor with knurled brass pivot screw
    - cyberpunk : Holographic Night-City Azimuth Radar HUD
    - steampunk : Antique Victorian Brass Astrolabe & Sextant with central clockwork gear
    """

    closed = Signal(object)

    def __init__(self, tokens: Optional[ThemeTokens] = None) -> None:
        super().__init__(None)
        self._tokens = tokens or get_theme_tokens()
        self._radius = 188
        self._half_mode = False
        self._opacity = max(0.35, min(1.0, self._tokens.tool_opacity / 100.0))
        self._ray1_deg = 0.0
        self._ray2_deg = 45.0
        self._drag_target: Optional[str] = None
        self._drag_offset = QPoint()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setWindowOpacity(self._opacity)
        self._sync_size()
        _center_on_primary(self)

    def _sync_size(self) -> None:
        c = self.geometry().center() if self.isVisible() else None
        dim = self._radius * 2 + 68
        self.resize(dim, dim)
        if c is not None:
            self.move(c.x() - dim // 2, c.y() - dim // 2)

    def _center(self) -> QPointF:
        return QPointF(self.width() / 2.0, self.height() / 2.0)

    def _ray_handle(self, deg: float) -> QPointF:
        c = self._center()
        rad = math.radians(deg)
        r = self._radius - 16.0
        return QPointF(c.x() + math.cos(rad) * r, c.y() - math.sin(rad) * r)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self.close()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            h1 = self._ray_handle(self._ray1_deg)
            h2 = self._ray_handle(self._ray2_deg)
            if math.hypot(pos.x() - h1.x(), pos.y() - h1.y()) <= 16.0:
                self._drag_target = "ray1"
            elif math.hypot(pos.x() - h2.x(), pos.y() - h2.y()) <= 16.0:
                self._drag_target = "ray2"
            else:
                self._drag_target = "move"
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if self._drag_target in ("ray1", "ray2"):
            c = self._center()
            ang = math.degrees(math.atan2(-(pos.y() - c.y()), pos.x() - c.x())) % 360.0
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                ang = round(ang / 5.0) * 5.0 % 360.0
            if self._drag_target == "ray1":
                self._ray1_deg = ang
            else:
                self._ray2_deg = ang
            self.update()
            return
        if self._drag_target == "move":
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            self.update()
            return

        h1 = self._ray_handle(self._ray1_deg)
        h2 = self._ray_handle(self._ray2_deg)
        if (
            math.hypot(pos.x() - h1.x(), pos.y() - h1.y()) <= 16.0
            or math.hypot(pos.x() - h2.x(), pos.y() - h2.y()) <= 16.0
        ):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_target = None

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            step = 0.07 if event.angleDelta().y() > 0 else -0.07
            self._opacity = max(0.3, min(1.0, self._opacity + step))
            self.setWindowOpacity(self._opacity)
            return
        delta = 16 if event.angleDelta().y() > 0 else -16
        self._radius = max(115, min(320, self._radius + delta))
        self._sync_size()
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        step = _nudge_step(event)
        if k == Qt.Key.Key_Escape:
            self.close()
        elif k == Qt.Key.Key_Space:
            self._half_mode = not self._half_mode
            self.update()
        elif k == Qt.Key.Key_R:
            self._ray1_deg, self._ray2_deg = 0.0, 45.0
            self.update()
        elif k == Qt.Key.Key_Left:
            self.move(self.x() - step, self.y())
            self.update()
        elif k == Qt.Key.Key_Right:
            self.move(self.x() + step, self.y())
            self.update()
        elif k == Qt.Key.Key_Up:
            self.move(self.x(), self.y() - step)
            self.update()
        elif k == Qt.Key.Key_Down:
            self.move(self.x(), self.y() + step)
            self.update()

    def _show_menu(self, gpos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(build_menu_qss(self._tokens))
        act_mode = QAction("Режим: 360° ↔ 180° (Space)", menu)
        act_mode.triggered.connect(lambda: (setattr(self, "_half_mode", not self._half_mode), self.update()))
        menu.addAction(act_mode)
        act_rst = QAction("Сбросить лучи 0° / 45° (R)", menu)
        act_rst.triggered.connect(lambda: (setattr(self, "_ray1_deg", 0.0), setattr(self, "_ray2_deg", 45.0), self.update()))
        menu.addAction(act_rst)
        menu.addSeparator()
        act_close = QAction("Закрыть (Esc / СКМ)", menu)
        act_close.triggered.connect(self.close)
        menu.addAction(act_close)
        menu.exec(gpos)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        st = self._tokens.style
        acc = QColor(self._tokens.accent)
        c = self._center()
        r = float(self._radius)
        dial_rect = QRectF(c.x() - r, c.y() - r, r * 2, r * 2)

        # 1. Bespoke Dial Body per Style
        if st == "glass":
            # Clear acrylic/crystal glass protractor
            gg = QLinearGradient(dial_rect.topLeft(), dial_rect.bottomRight())
            gg.setColorAt(0.0, QColor(255, 255, 255, 82))
            gg.setColorAt(0.5, QColor(180, 220, 255, 36))
            gg.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 70))
            p.setPen(QPen(QColor(255, 255, 255, 210), 2.2))
            p.setBrush(QBrush(gg))
            tick_maj, tick_min, num_col = QColor("#FFFFFF"), QColor(255, 255, 255, 165), QColor("#FFFFFF")
            font_name = "Segoe UI"
        elif st == "skeuo":
            # Brushed stainless steel machinist protractor with metallic conical sheen!
            steel = QConicalGradient(c, 35.0)
            steel.setColorAt(0.0, QColor(210, 218, 228, 195))
            steel.setColorAt(0.25, QColor(118, 128, 142, 190))
            steel.setColorAt(0.5, QColor(225, 232, 240, 195))
            steel.setColorAt(0.75, QColor(102, 112, 126, 190))
            steel.setColorAt(1.0, QColor(210, 218, 228, 195))
            p.setPen(QPen(QColor("#334155"), 2.5))
            p.setBrush(QBrush(steel))
            tick_maj, tick_min, num_col = QColor("#0F172A"), QColor("#334155"), QColor("#0F172A")
            font_name = "Consolas"
        elif st == "cyberpunk":
            # Holographic Night-City Azimuth Radar HUD
            p.setPen(QPen(acc, 2.2))
            p.setBrush(QColor(5, 8, 18, 178))
            tick_maj, tick_min, num_col = QColor("#FCEE0A"), QColor("#00F0FF"), QColor("#FCEE0A")
            font_name = "Consolas"
        elif st == "steampunk":
            # Victorian Antique Brass Astrolabe & Sextant!
            astro = QRadialGradient(c, r)
            astro.setColorAt(0.0, QColor(28, 18, 10, 140))
            astro.setColorAt(0.72, QColor(58, 36, 16, 175))
            astro.setColorAt(0.90, QColor(186, 126, 44, 215))
            astro.setColorAt(1.0, QColor(248, 214, 134, 235))
            p.setPen(QPen(QColor("#FCE3A6"), 2.8))
            p.setBrush(QBrush(astro))
            tick_maj, tick_min, num_col = QColor("#FCE3A6"), QColor("#D99B43"), QColor("#FFF4D6")
            font_name = "Georgia"
        else:
            br, bg, bb = self._tokens.toolbar_bg_rgba
            p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 220), 1.8))
            p.setBrush(QColor(br, bg, bb, 150))
            tick_maj, tick_min, num_col = QColor("#F1F5F9"), QColor("#94A3B8"), QColor("#E2E8F0")
            font_name = "Consolas"

        if self._half_mode:
            p.drawPie(dial_rect, 0, 180 * 16)
        else:
            p.drawEllipse(c, r, r)

        # 2. Style-specific decorative internal rings
        if st == "cyberpunk":
            p.setBrush(Qt.BrushStyle.NoBrush)
            for frac in (0.35, 0.65, 0.85):
                p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 75), 1.0, Qt.PenStyle.DashLine))
                p.drawEllipse(c, r * frac, r * frac)
        elif st == "steampunk":
            # Ornate astrolabe brass rings + central clockwork gear!
            p.setPen(QPen(QColor(252, 227, 166, 130), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r * 0.78, r * 0.78)
            p.drawEllipse(c, r * 0.50, r * 0.50)
            p.setPen(QPen(QColor("#FCE3A6"), 1.2))
            p.setBrush(QColor(180, 118, 38, 125))
            _draw_gear(p, c, 24.0, 18.0, teeth=12)
        elif st == "skeuo":
            # Cutout inner clear window like a real metal protractor!
            p.setPen(QPen(QColor("#475569"), 1.5))
            p.setBrush(QColor(255, 255, 255, 45))
            p.drawEllipse(c, r * 0.68, r * 0.68)

        # 3. Crisp Degree Ticks (1° / 5° / 10° / 30°)
        p.setFont(QFont(font_name, 8, QFont.Weight.Bold))
        max_deg = 181 if self._half_mode else 360
        for deg in range(0, max_deg):
            if deg % 5 != 0 and self._radius < 150:
                continue
            rad = math.radians(deg)
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            if deg % 30 == 0 or deg % 45 == 0:
                tl = 15.0
                p.setPen(QPen(tick_maj, 1.5))
            elif deg % 10 == 0:
                tl = 10.0
                p.setPen(QPen(tick_min, 1.1))
            elif deg % 5 == 0:
                tl = 7.0
                p.setPen(QPen(QColor(tick_min.red(), tick_min.green(), tick_min.blue(), 150), 1.0))
            else:
                tl = 3.5
                p.setPen(QPen(QColor(tick_min.red(), tick_min.green(), tick_min.blue(), 80), 0.8))
            p.drawLine(
                QPointF(c.x() + cos_a * (r - tl), c.y() - sin_a * (r - tl)),
                QPointF(c.x() + cos_a * r, c.y() - sin_a * r),
            )
            if deg % 30 == 0 and (not self._half_mode or deg <= 180):
                if deg == 360:
                    continue
                lx = c.x() + cos_a * (r - 28.0)
                ly = c.y() - sin_a * (r - 28.0)
                p.setPen(num_col)
                p.drawText(QRectF(lx - 18, ly - 8, 36, 16), Qt.AlignmentFlag.AlignCenter, f"{deg}°")

        # 4. Angle Sector between Ray 1 and Ray 2
        diff = (self._ray2_deg - self._ray1_deg) % 360.0
        if diff > 180.0:
            start_deg = self._ray2_deg
            span_deg = 360.0 - diff
        else:
            start_deg = self._ray1_deg
            span_deg = diff

        pie_r = r * 0.62
        pie_rect = QRectF(c.x() - pie_r, c.y() - pie_r, pie_r * 2, pie_r * 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(acc.red(), acc.green(), acc.blue(), 58))
        p.drawPie(pie_rect, int(round(start_deg * 16)), int(round(span_deg * 16)))
        p.setPen(QPen(QColor("#FCEE0A") if st == "cyberpunk" else acc, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(pie_rect, int(round(start_deg * 16)), int(round(span_deg * 16)))

        # 5. Center Pivot (knurled brass screw for Skeuo, crosshair for others)
        if st == "skeuo":
            p.setPen(QPen(QColor("#422006"), 1.2))
            p.setBrush(QColor("#EAB308"))
            p.drawEllipse(c, 7.0, 7.0)
            p.setPen(QPen(QColor("#422006"), 1.4))
            p.drawLine(QPointF(c.x() - 4, c.y() - 4), QPointF(c.x() + 4, c.y() + 4))
        else:
            p.setPen(QPen(QColor("#FCEE0A") if st == "cyberpunk" else QColor(255, 255, 255, 195), 1.3))
            p.drawLine(QPointF(c.x() - 9, c.y()), QPointF(c.x() + 9, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 9), QPointF(c.x(), c.y() + 9))

        # 6. Draggable Angle Rays & Handles
        ray_cols = ("#FCE3A6", "#F97316") if st == "steampunk" else (
            ("#00F0FF", "#FF0055") if st == "cyberpunk" else ("#38BDF8", "#F43F5E")
        )
        for deg, col in ((self._ray1_deg, ray_cols[0]), (self._ray2_deg, ray_cols[1])):
            rad = math.radians(deg)
            tip = QPointF(c.x() + math.cos(rad) * r, c.y() - math.sin(rad) * r)
            p.setPen(QPen(QColor(col), 2.5))
            p.drawLine(c, tip)
            h = self._ray_handle(deg)
            p.setPen(QPen(QColor("#FFFFFF"), 1.8))
            p.setBrush(QColor(col))
            if st == "cyberpunk":
                p.drawRect(QRectF(h.x() - 6, h.y() - 6, 12, 12))
            else:
                p.drawEllipse(h, 6.8, 6.8)

        # 7. Live Telemetry Pill below center
        dpr = float(self.devicePixelRatioF())
        gc = self.geometry().center()
        pill = QRectF(c.x() - 92, c.y() + 24, 184, 44)
        p.setPen(QPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#E5B45C") if st == "steampunk" else acc), 1.4))
        p.setBrush(QColor(26, 17, 11, 238) if st == "steampunk" else QColor(12, 16, 28, 236))
        if st == "cyberpunk":
            p.drawPath(_chamfer_rect_path(pill, 7.0))
        else:
            p.drawRoundedRect(pill, 9.0, 9.0)

        p.setFont(QFont(font_name, 11, QFont.Weight.Bold))
        p.setPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#FCE3A6") if st == "steampunk" else QColor("#FFFFFF")))
        ang_lbl = f"AZM {span_deg:.1f}°" if st == "cyberpunk" else (
            f"{span_deg:.1f}°  ({180.0 - span_deg:.1f}°)" if span_deg <= 180 else f"{span_deg:.1f}°"
        )
        p.drawText(QRectF(pill.x(), pill.y() + 2, pill.width(), 20), Qt.AlignmentFlag.AlignCenter, ang_lbl)
        p.setFont(QFont("Consolas", 7))
        p.setPen(QColor("#94A3B8"))
        p.drawText(
            QRectF(pill.x() + 4, pill.y() + 24, pill.width() - 8, 16),
            Qt.AlignmentFlag.AlignCenter,
            f"A:{self._ray1_deg:.0f}° B:{self._ray2_deg:.0f}° • {int(round(gc.x() * dpr))},{int(round(gc.y() * dpr))}",
        )
        p.end()

    def closeEvent(self, event) -> None:
        self.closed.emit(self)
        super().closeEvent(event)
