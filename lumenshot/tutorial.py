"""Visual 60 FPS animated video-instruction for LumenShot using REAL UI buttons & icons.

Shows exact toolbar buttons being hovered and clicked, with immediate visual outcomes.
Lazy-loaded: 0 KB RAM and 0 timers when closed.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME
from .config import AppConfig
from .icons import _draw_gear, create_app_icon, create_app_pixmap, make_tool_icon
from .theme import ThemeTokens, build_dialog_qss


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class AnimatedDemoCanvas(QWidget):
    """60 FPS animated video-instruction rendering actual LumenShot UI buttons & toolbars."""

    def __init__(self, tokens: ThemeTokens, is_ru: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._is_ru = is_ru
        self._scene = 0
        self._t = 0.0  # 0.0 .. 1.0 (6.0 sec per loop)
        self._paused = False
        self.setMinimumSize(620, 340)

        # Pre-render real LumenShot tool icons in the user's active style!
        self._icons: Dict[str, QPixmap] = {}
        icon_specs = [
            ("select", "#E2E8F0"),
            ("pen", "#E2E8F0"),
            ("arrow", "#E2E8F0"),
            ("rect", "#E2E8F0"),
            ("step", "#E2E8F0"),
            ("spotlight", "#E2E8F0"),
            ("fill", "#E2E8F0"),
            ("copy", "#FFFFFF"),
            ("save", "#E2E8F0"),
            ("quicksave", "#FACC15"),
            ("pin", "#38BDF8"),
            ("ocr", "#34D399"),
            ("qr", "#FBBF24"),
            ("record", "#E2E8F0"),
            ("beautify", "#C084FC"),
            ("edit", "#A5B4FC"),
        ]
        for name, col in icon_specs:
            ic = make_tool_icon(name, col, size=20, style=tokens.style, accent=tokens.accent)
            self._icons[name] = ic.pixmap(20, 20)

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_scene(self, idx: int) -> None:
        self._scene = idx
        self._t = 0.0
        self.update()

    def toggle_pause(self) -> bool:
        self._paused = not self._paused
        return self._paused

    def stop(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        if not self._paused:
            self._t = (self._t + 0.016 / 6.0) % 1.0
            self.update()

    def _draw_ui_button(
        self,
        p: QPainter,
        rect: QRectF,
        icon_name: str,
        checked: bool = False,
        hovered: bool = False,
        pressed: bool = False,
        primary: bool = False,
        label: str = "",
    ) -> None:
        acc = QColor(self._tokens.accent)
        dy = 1.5 if pressed else 0.0
        r = rect.translated(0, dy)
        rad = float(self._tokens.btn_radius)

        if primary:
            p.setPen(QPen(QColor(255, 255, 255, 90), 1.2))
            p.setBrush(acc.darker(115) if pressed else acc)
        elif checked:
            p.setPen(QPen(acc, 1.6))
            p.setBrush(QColor(acc.red(), acc.green(), acc.blue(), 95))
        elif hovered:
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.0))
            p.setBrush(QColor(255, 255, 255, 36))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, rad, rad)

        pm = self._icons.get(icon_name)
        if label:
            if pm:
                p.drawPixmap(int(r.x() + 7), int(r.center().y() - 9), 18, 18, pm)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(QFont(self._tokens.font_family, 8, QFont.Weight.Bold))
            p.drawText(QRectF(r.x() + 26, r.y(), r.width() - 30, r.height()), Qt.AlignmentFlag.AlignCenter, label)
        elif pm:
            p.drawPixmap(int(r.center().x() - 10), int(r.center().y() - 10), 20, 20, pm)

    def _draw_toolbar_frame(self, p: QPainter, rect: QRectF) -> None:
        br, bg, bb = self._tokens.toolbar_bg_rgba
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawRoundedRect(rect.translated(0, 4), float(self._tokens.radius), float(self._tokens.radius))
        p.setPen(QPen(QColor(self._tokens.accent) if self._tokens.style == "cyberpunk" else QColor(255, 255, 255, 55), 1.2))
        p.setBrush(QColor(br, bg, bb, 238))
        p.drawRoundedRect(rect, float(self._tokens.radius), float(self._tokens.radius))

    def _draw_keycap(self, p: QPainter, x: float, y: float, label: str, pressed: bool, accent: QColor) -> None:
        font = QFont("Consolas", 9, QFont.Weight.Bold)
        p.setFont(font)
        w = max(48.0, p.fontMetrics().horizontalAdvance(label) + 20.0)
        h = 26.0
        dy = 2.0 if pressed else 0.0
        rect = QRectF(x, y + dy, w, h)
        if not pressed:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 130))
            p.drawRoundedRect(rect.translated(0, 3.0), 6.0, 6.0)
        p.setPen(QPen(accent if pressed else QColor(255, 255, 255, 75), 1.5))
        p.setBrush(accent if pressed else QColor(24, 30, 48, 240))
        p.drawRoundedRect(rect, 6.0, 6.0)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def _draw_mouse_mmb(self, p: QPainter, x: float, y: float, pressed: bool, accent: QColor) -> None:
        # Mini mouse icon highlighting the middle scroll wheel!
        body = QRectF(x, y, 26, 38)
        p.setPen(QPen(accent if pressed else QColor(255, 255, 255, 90), 1.5))
        p.setBrush(QColor(20, 26, 42, 235))
        p.drawRoundedRect(body, 12.0, 12.0)
        p.drawLine(QPointF(x, y + 15), QPointF(x + 26, y + 15))
        wheel = QRectF(x + 10.5, y + 5, 5, 9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent if pressed else QColor("#94A3B8"))
        p.drawRoundedRect(wheel, 2.5, 2.5)
        if pressed:
            p.setPen(QPen(accent, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x + 13, y + 9.5), 10, 10)

    def _draw_cursor(self, p: QPainter, pos: QPointF, clicking: bool = False) -> None:
        if clicking:
            acc = QColor(self._tokens.accent)
            p.setPen(QPen(acc, 2.0))
            p.setBrush(QColor(acc.red(), acc.green(), acc.blue(), 65))
            p.drawEllipse(pos, 13.0, 13.0)
        path = QPainterPath()
        path.moveTo(pos)
        path.lineTo(pos + QPointF(0, 17))
        path.lineTo(pos + QPointF(4.8, 12.6))
        path.lineTo(pos + QPointF(8.5, 19.5))
        path.lineTo(pos + QPointF(11.2, 18.0))
        path.lineTo(pos + QPointF(7.6, 11.2))
        path.lineTo(pos + QPointF(13.5, 10.8))
        path.closeSubpath()
        p.setPen(QPen(QColor("#0F172A"), 1.6))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(path)

    def _draw_arrow_vec(self, p: QPainter, a: QPointF, b: QPointF, col: QColor, reversed_dir: bool = False) -> None:
        p1, p2 = (b, a) if reversed_dir else (a, b)
        dx, dy = p2.x() - p1.x(), p2.y() - p1.y()
        if math.hypot(dx, dy) < 2.0:
            return
        ang = math.atan2(dy, dx)
        head = 15.0
        p.setPen(QPen(col, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(p1, QPointF(p2.x() - math.cos(ang) * 9, p2.y() - math.sin(ang) * 9))
        w1 = QPointF(p2.x() - head * math.cos(ang - 0.45), p2.y() - head * math.sin(ang - 0.45))
        w2 = QPointF(p2.x() - head * math.cos(ang + 0.45), p2.y() - head * math.sin(ang + 0.45))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawPolygon(QPolygonF([p2, w1, w2]))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        acc = QColor(self._tokens.accent)

        stage = QRectF(2, 2, w - 4, h - 4)
        p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 150), 1.4))
        p.setBrush(QColor("#0A0E19"))
        p.drawRoundedRect(stage, float(self._tokens.radius), float(self._tokens.radius))

        clip = QPainterPath()
        clip.addRoundedRect(stage.adjusted(1, 1, -1, -1), max(2.0, float(self._tokens.radius) - 1), max(2.0, float(self._tokens.radius) - 1))
        p.setClipPath(clip)

        if self._scene == 0:
            self._paint_scene_capture(p, w, h, acc)
        elif self._scene == 1:
            self._paint_scene_editor(p, w, h, acc)
        elif self._scene == 2:
            self._paint_scene_beautify_ocr(p, w, h, acc)
        elif self._scene == 3:
            self._paint_scene_dragdrop_rec(p, w, h, acc)
        else:
            self._paint_scene_tools(p, w, h, acc)

        # Playback timeline bar
        prog_y = h - 6.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 28))
        p.drawRect(QRectF(14, prog_y, w - 28, 3.0))
        p.setBrush(acc)
        p.drawRect(QRectF(14, prog_y, (w - 28) * self._t, 3.0))
        p.end()

    # Scene 0: PrintScreen -> Smart Snap / Drag Selection -> Real Action Bar -> Click Copy!
    def _paint_scene_capture(self, p: QPainter, w: float, h: float, acc: QColor) -> None:
        t = self._t
        win1 = QRectF(56, 54, 240, 155)
        win2 = QRectF(320, 74, 240, 165)
        for wr, title in ((win1, "Chrome"), (win2, "Telegram")):
            p.setPen(QPen(QColor(255, 255, 255, 35), 1))
            p.setBrush(QColor("#162033"))
            p.drawRoundedRect(wr, 8, 8)
            p.setBrush(QColor("#1E293B"))
            p.drawRoundedRect(QRectF(wr.x(), wr.y(), wr.width(), 24), 8, 8)
            p.setPen(QColor("#94A3B8"))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(wr.x() + 10, wr.y() + 4, 120, 16), title)

        pressed_prtsc = 0.04 <= t <= 0.18
        if t > 0.10:
            p.fillRect(QRectF(0, 0, w, h), QColor(5, 8, 16, 130))

        sel = QRectF(108, 76, 360, 156)
        if t < 0.22:
            cur = QPointF(_lerp(200, sel.left(), _ease(t / 0.22)), _lerp(250, sel.top(), _ease(t / 0.22)))
            self._draw_cursor(p, cur, False)
        elif t < 0.52:
            k = _ease((t - 0.22) / 0.28)
            cur_sel = QRectF(sel.left(), sel.top(), _lerp(12, sel.width(), k), _lerp(12, sel.height(), k))
            p.setPen(QPen(acc, 2.0))
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRect(cur_sel)
            self._draw_cursor(p, cur_sel.bottomRight(), True)
        else:
            p.setPen(QPen(acc, 2.0))
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRect(sel)

            # REAL Action Toolbar directly below selection!
            bar = QRectF(sel.right() - 322, sel.bottom() + 10, 322, 42)
            self._draw_toolbar_frame(p, bar)
            copy_r = QRectF(bar.x() + 6, bar.y() + 5, 96, 32)
            copy_hover = t >= 0.68
            copy_click = 0.74 <= t <= 0.86
            self._draw_ui_button(
                p, copy_r, "copy", primary=True, hovered=copy_hover, pressed=copy_click,
                label="Копировать" if self._is_ru else "Copy",
            )
            for idx, ic in enumerate(("save", "quicksave", "pin", "ocr", "qr", "beautify")):
                self._draw_ui_button(p, QRectF(bar.x() + 108 + idx * 35, bar.y() + 5, 32, 32), ic)

            if t < 0.72:
                k = _ease((t - 0.52) / 0.20)
                cur = QPointF(_lerp(sel.right(), copy_r.center().x(), k), _lerp(sel.bottom(), copy_r.center().y(), k))
            else:
                cur = copy_r.center()
            self._draw_cursor(p, cur, copy_click)

            if t >= 0.82:
                toast = QRectF(w / 2 - 80, 18, 160, 28)
                p.setPen(QPen(QColor("#34D399"), 1.2))
                p.setBrush(QColor(15, 20, 32, 240))
                p.drawRoundedRect(toast, 14, 14)
                p.setPen(QColor("#34D399"))
                p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                p.drawText(toast, Qt.AlignmentFlag.AlignCenter, "✓ Скопировано!" if self._is_ru else "✓ Copied!")

        self._draw_keycap(p, 16, 14, "PrintScreen", pressed_prtsc, acc)

    # Scene 1: Real 2-column Drawing Bar -> Click Arrow -> Draw -> Middle-Click Flip -> Click Step ①②③!
    def _paint_scene_editor(self, p: QPainter, w: float, h: float, acc: QColor) -> None:
        t = self._t
        canvas = QRectF(42, 48, 430, 240)
        p.setPen(QPen(acc, 2.0))
        p.setBrush(QColor("#141C2E"))
        p.drawRoundedRect(canvas, 6, 6)

        # REAL 2-column Drawing Toolbar on the right!
        dbar = QRectF(canvas.right() + 12, 48, 82, 240)
        self._draw_toolbar_frame(p, dbar)
        grid_icons = ["select", "pen", "arrow", "rect", "step", "spotlight", "fill"]
        btn_rects: Dict[str, QRectF] = {}
        for idx, ic in enumerate(grid_icons):
            r = QRectF(dbar.x() + 6 + (idx % 2) * 36, dbar.y() + 8 + (idx // 2) * 36, 32, 32)
            btn_rects[ic] = r
            checked = (ic == "arrow" and 0.14 <= t < 0.64) or (ic == "step" and t >= 0.68)
            pressed = (ic == "arrow" and 0.10 <= t <= 0.17) or (ic == "step" and 0.64 <= t <= 0.71)
            self._draw_ui_button(p, r, ic, checked=checked, pressed=pressed)

        # Step 1: Click Arrow button (0..0.18), draw arrow (0.18..0.38), Middle-Click Flip (0.44..0.58)
        a1 = QPointF(110, 215)
        a2 = QPointF(300, 120)
        if t >= 0.20:
            k = _ease(min(1.0, (t - 0.20) / 0.18))
            tip = QPointF(_lerp(a1.x(), a2.x(), k), _lerp(a1.y(), a2.y(), k))
            flipped = 0.46 <= t
            self._draw_arrow_vec(p, a1, tip, QColor("#F43F5E"), reversed_dir=flipped)

        # Step 2: Click Step ① button (0.64), stamp ① ② ③
        step_pts = [(350, 115, "1"), (405, 165, "2"), (360, 225, "3")]
        for i, (sx, sy, num) in enumerate(step_pts):
            if t >= 0.74 + i * 0.08:
                p.setPen(QPen(QColor("#FFFFFF"), 2.0))
                p.setBrush(acc)
                p.drawEllipse(QPointF(sx, sy), 14, 14)
                p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(QRectF(sx - 14, sy - 14, 28, 28), Qt.AlignmentFlag.AlignCenter, num)

        mmb_pressed = 0.43 <= t <= 0.56
        self._draw_mouse_mmb(p, 56, 62, mmb_pressed, QColor("#F43F5E"))
        p.setPen(QColor("#CBD5E1"))
        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        p.drawText(QRectF(90, 72, 130, 18), "СКМ ⇄" if self._is_ru else "MMB ⇄")

        # Animated cursor path
        if t < 0.17:
            cur = btn_rects["arrow"].center()
            clicking = t >= 0.10
        elif t < 0.38:
            k = _ease((t - 0.17) / 0.21)
            cur = QPointF(_lerp(a1.x(), a2.x(), k), _lerp(a1.y(), a2.y(), k))
            clicking = True
        elif t < 0.62:
            cur = QPointF(215, 168)
            clicking = mmb_pressed
        elif t < 0.72:
            cur = btn_rects["step"].center()
            clicking = t >= 0.64
        else:
            si = min(2, int((t - 0.72) / 0.08))
            cur = QPointF(step_pts[si][0], step_pts[si][1])
            clicking = True
        self._draw_cursor(p, cur, clicking)

    # Scene 2: Real Action Bar -> Click Sparkle (Beautify) -> Click OCR -> Text Preview Window!
    def _paint_scene_beautify_ocr(self, p: QPainter, w: float, h: float, acc: QColor) -> None:
        t = self._t
        card = QRectF(150, 44, 310, 165)

        bar = QRectF(150, 250, 310, 42)
        self._draw_toolbar_frame(p, bar)
        b_copy = QRectF(bar.x() + 6, bar.y() + 5, 76, 32)
        self._draw_ui_button(p, b_copy, "copy", primary=True, label="Copy")
        action_icons = ["save", "pin", "ocr", "qr", "beautify"]
        ab_rects: Dict[str, QRectF] = {}
        for idx, ic in enumerate(action_icons):
            r = QRectF(bar.x() + 90 + idx * 42, bar.y() + 5, 34, 32)
            ab_rects[ic] = r
            checked = ic == "beautify" and t >= 0.22
            pressed = (ic == "beautify" and 0.16 <= t <= 0.24) or (ic == "ocr" and 0.54 <= t <= 0.62)
            self._draw_ui_button(p, r, ic, checked=checked, pressed=pressed)

        # Live Beautify gradient card morphs in at t >= 0.22!
        bk = _ease((t - 0.22) / 0.18) if t >= 0.22 else 0.0
        if bk > 0.01:
            pad = 22.0 * bk
            outer = card.adjusted(-pad, -pad, pad, pad)
            grad = QLinearGradient(outer.topLeft(), outer.bottomRight())
            grad.setColorAt(0.0, acc)
            grad.setColorAt(0.5, QColor("#8B5CF6"))
            grad.setColorAt(1.0, QColor("#EC4899"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(outer, 10, 10)

        p.setPen(QPen(QColor(255, 255, 255, 85), 1.2))
        p.setBrush(QColor("#141B2D"))
        p.drawRoundedRect(card, 12 * bk + 2, 12 * bk + 2)

        p.setPen(QColor("#E2E8F0"))
        p.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        p.drawText(QRectF(card.x() + 18, card.y() + 28, 270, 24), "LumenShot OCR Ready")
        p.setPen(QColor("#94A3B8"))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(card.x() + 18, card.y() + 58, 270, 24), "Распознавание текста RU + EN")

        # OCR Scan Beam + Result Popup after clicking OCR button (t >= 0.60)
        if 0.60 <= t <= 0.78:
            sk = (t - 0.60) / 0.18
            sy = _lerp(card.top() + 12, card.bottom() - 12, sk)
            p.setPen(QPen(QColor("#34D399"), 2.5))
            p.drawLine(QPointF(card.left() + 10, sy), QPointF(card.right() - 10, sy))
        elif t > 0.78:
            pop = QRectF(215, 76, 230, 102)
            self._draw_toolbar_frame(p, pop)
            p.setPen(QColor("#34D399"))
            p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
            p.drawText(QRectF(pop.x() + 12, pop.y() + 8, 200, 18), "OCR ✓")
            p.setPen(QColor("#FFFFFF"))
            p.setFont(QFont("Consolas", 8))
            p.drawText(QRectF(pop.x() + 12, pop.y() + 30, 206, 28), "LumenShot OCR Ready")
            p.setBrush(acc)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(pop.right() - 92, pop.bottom() - 30, 80, 22), 5, 5)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(QRectF(pop.right() - 92, pop.bottom() - 30, 80, 22), Qt.AlignmentFlag.AlignCenter, "Copy")

        # Cursor moves from Beautify button -> OCR button
        if t < 0.35:
            cur = ab_rects["beautify"].center()
            clicking = 0.16 <= t <= 0.24
        else:
            k = _ease(min(1.0, (t - 0.35) / 0.18))
            cur = QPointF(
                _lerp(ab_rects["beautify"].center().x(), ab_rects["ocr"].center().x(), k),
                ab_rects["ocr"].center().y(),
            )
            clicking = 0.54 <= t <= 0.62
        self._draw_cursor(p, cur, clicking)

    # Scene 3: Real REC button + Drag & Drop Mini-Preview into Telegram!
    def _paint_scene_dragdrop_rec(self, p: QPainter, w: float, h: float, acc: QColor) -> None:
        t = self._t
        chat = QRectF(38, 42, 265, 250)
        p.setPen(QPen(QColor(255, 255, 255, 45), 1))
        p.setBrush(QColor("#141E30"))
        p.drawRoundedRect(chat, 10, 10)
        p.setPen(QColor("#38BDF8"))
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.drawText(QRectF(chat.x() + 14, chat.y() + 10, 180, 20), "Telegram / Discord")

        # Real Drag & Drop mini-preview card (with real Copy/Edit/Pin icons!)
        start_pt = QPointF(465, 196)
        end_pt = QPointF(172, 168)
        if t < 0.25:
            pos = start_pt
            dragging = False
        elif t < 0.70:
            k = _ease((t - 0.25) / 0.45)
            pos = QPointF(_lerp(start_pt.x(), end_pt.x(), k), _lerp(start_pt.y(), end_pt.y(), k))
            dragging = True
        else:
            pos = end_pt
            dragging = False
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(52, 211, 153, 45))
            p.drawRoundedRect(QRectF(pos.x() - 78, pos.y() - 56, 156, 112), 12, 12)

        card = QRectF(pos.x() - 70, pos.y() - 48, 140, 96)
        self._draw_toolbar_frame(p, card)
        thumb = QRectF(card.x() + 8, card.y() + 8, card.width() - 16, 52)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1E293B"))
        p.drawRoundedRect(thumb, 6, 6)
        p.setPen(QColor("#34D399") if t >= 0.70 else QColor("#F8FAFC"))
        p.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        p.drawText(thumb, Qt.AlignmentFlag.AlignCenter, "PNG ✓" if t >= 0.70 else "↕ Drag & Drop")
        for idx, ic in enumerate(("copy", "edit", "pin", "save")):
            self._draw_ui_button(p, QRectF(card.x() + 10 + idx * 30, card.bottom() - 32, 26, 26), ic)

        self._draw_cursor(p, pos + QPointF(8, -8), dragging)

    # Scene 4: Screen Tools (Ruler + Realistic Magnifying Glass + Protractor) rendered in active style!
    def _paint_scene_tools(self, p: QPainter, w: float, h: float, acc: QColor) -> None:
        t = self._t
        st = self._tokens.style

        # 1. Style-specific Ruler
        rx = _lerp(36, 72, math.sin(t * math.pi))
        ruler = QRectF(rx, 42, 270, 48)
        if st == "skeuo":
            wg = QLinearGradient(ruler.topLeft(), ruler.bottomLeft())
            wg.setColorAt(0.0, QColor("#EBC48A"))
            wg.setColorAt(1.0, QColor("#9C672A"))
            p.setPen(QPen(QColor("#5C3712"), 1.6))
            p.setBrush(QBrush(wg))
            p.drawRoundedRect(ruler, 4, 4)
            rtick = QColor("#2D1808")
        elif st == "steampunk":
            bg = QLinearGradient(ruler.topLeft(), ruler.bottomLeft())
            bg.setColorAt(0.0, QColor("#E2B362"))
            bg.setColorAt(1.0, QColor("#3A210B"))
            p.setPen(QPen(QColor("#FCE3A6"), 1.6))
            p.setBrush(QBrush(bg))
            p.drawRoundedRect(ruler, 4, 4)
            rtick = QColor("#FCE3A6")
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 210), 1.6))
            p.setBrush(QColor(255, 255, 255, 48))
            p.drawRoundedRect(ruler, 14, 14)
            rtick = QColor("#FFFFFF")
        else:
            self._draw_toolbar_frame(p, ruler)
            rtick = QColor("#FCEE0A") if st == "cyberpunk" else QColor("#E2E8F0")

        p.setPen(QPen(rtick, 1.0))
        for x in range(10, 265, 10):
            th = 13 if x % 50 == 0 else 6
            p.drawLine(QPointF(ruler.x() + x, ruler.y() + 1), QPointF(ruler.x() + x, ruler.y() + th))
        p.setPen(rtick)
        p.setFont(QFont("Georgia" if st == "steampunk" else "Consolas", 8, QFont.Weight.Bold))
        p.drawText(QRectF(ruler.x(), ruler.y() + 24, ruler.width(), 18), Qt.AlignmentFlag.AlignCenter, "270 px • Ctrl+Alt+R")

        # 2. Style-specific Protractor with rotating ray
        pc = QPointF(168, 224)
        pr = 74.0
        if st == "steampunk":
            p.setPen(QPen(QColor("#FCE3A6"), 2.4))
            p.setBrush(QColor(58, 36, 16, 200))
            p.drawEllipse(pc, pr, pr)
            p.setBrush(QColor("#C6832B"))
            _draw_gear(p, pc, 20, 15, 10)
        elif st == "skeuo":
            p.setPen(QPen(QColor("#475569"), 2.2))
            p.setBrush(QColor(180, 190, 205, 175))
            p.drawEllipse(pc, pr, pr)
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 215), 2.0))
            p.setBrush(QColor(255, 255, 255, 42))
            p.drawEllipse(pc, pr, pr)
        else:
            p.setPen(QPen(acc, 1.8))
            p.setBrush(QColor(10, 14, 26, 185))
            p.drawEllipse(pc, pr, pr)

        ang_deg = 15.0 + 70.0 * (0.5 - 0.5 * math.cos(t * 2 * math.pi))
        p.setPen(QPen(QColor("#00F0FF") if st == "cyberpunk" else QColor("#38BDF8"), 2.0))
        p.drawLine(pc, QPointF(pc.x() + pr, pc.y()))
        rad = math.radians(ang_deg)
        p.setPen(QPen(QColor("#FF0055") if st == "cyberpunk" else QColor("#F43F5E"), 2.0))
        p.drawLine(pc, QPointF(pc.x() + math.cos(rad) * pr, pc.y() - math.sin(rad) * pr))
        p.setPen(QColor("#0F172A") if st == "skeuo" else QColor("#FFFFFF"))
        p.drawText(QRectF(pc.x() - 30, pc.y() + 14, 60, 16), Qt.AlignmentFlag.AlignCenter, f"{ang_deg:.0f}°")

        # 3. Style-specific Magnifying Glass gliding over pixels!
        mc = QPointF(440 + math.cos(t * 2 * math.pi) * 26, 164 + math.sin(t * 2 * math.pi) * 16)
        mr = 58.0
        p.save()
        p.translate(mc)
        p.rotate(45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(
            QColor("#5C2B10") if st == "skeuo" else (
                QColor("#7A4918") if st == "steampunk" else (
                    QColor(255, 255, 255, 95) if st == "glass" else QColor("#334155")
                )
            )
        )
        p.drawRoundedRect(QRectF(mr - 2, -8, 52, 16), 8, 8)
        p.setBrush(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#FCE3A6") if st == "steampunk" else acc))
        p.drawRoundedRect(QRectF(mr + 8, -7, 5, 14), 2, 2)
        p.restore()

        if st == "steampunk":
            p.setPen(QPen(QColor("#3B1F06"), 1.2))
            p.setBrush(QColor("#C6832B"))
            _draw_gear(p, mc, mr + 9, mr + 2, 16)
            p.setPen(QPen(QColor("#FCE3A6"), 4.5))
            p.setBrush(QColor(26, 18, 12, 230))
            p.drawEllipse(mc, mr, mr)
        elif st == "cyberpunk":
            octp = QPainterPath()
            for i in range(8):
                a = math.radians(i * 45 + 22.5)
                pt = QPointF(mc.x() + math.cos(a) * mr, mc.y() + math.sin(a) * mr)
                octp.moveTo(pt) if i == 0 else octp.lineTo(pt)
            octp.closeSubpath()
            p.setPen(QPen(acc, 3.8))
            p.setBrush(QColor(8, 12, 24, 230))
            p.drawPath(octp)
        elif st == "skeuo":
            p.setPen(QPen(QColor("#E2E8F0"), 5.5))
            p.setBrush(QColor(22, 32, 50, 225))
            p.drawEllipse(mc, mr, mr)
        elif st == "glass":
            p.setPen(QPen(QColor(255, 255, 255, 230), 4.5))
            p.setBrush(QColor(255, 255, 255, 36))
            p.drawEllipse(mc, mr, mr)
        else:
            p.setPen(QPen(acc, 4.5))
            p.setBrush(QColor(22, 32, 50, 225))
            p.drawEllipse(mc, mr, mr)

        zoom_val = 4 if t < 0.5 else 8
        p.setPen(QColor("#FCEE0A") if st == "cyberpunk" else (QColor("#FCE3A6") if st == "steampunk" else QColor("#34D399")))
        p.setFont(QFont("Consolas", 14, QFont.Weight.Bold))
        p.drawText(QRectF(mc.x() - 34, mc.y() - 12, 68, 24), Qt.AlignmentFlag.AlignCenter, f"{zoom_val}×")


class TutorialDialog(QDialog):
    """Visual animated video-instruction with clickable chapter buttons & real UI elements."""

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        tokens = config.theme()
        is_ru = config.language == "ru"

        self._titles: List[Tuple[str, str]] = (
            [
                ("1/5  Захват области и кнопка Копировать", "PrintScreen • Выдели область → нажми Копировать"),
                ("2/5  Стрелка, инверсия колёсиком и Шаги ①②③", "Нажми Стрелка → СКМ переворачивает стрелку"),
                ("3/5  Кнопки Студийный фон и Офлайн OCR", "Нажми ✨ для градиента • Нажми OCR для текста"),
                ("4/5  Всплывающее Drag & Drop мини-превью", "Хватай миниатюру и перетаскивай прямо в чат"),
                ("5/5  Экранные инструменты поверх окон", "Линейка (Ctrl+Alt+R) • Лупа (Ctrl+Alt+M) • Транспортир"),
            ]
            if is_ru
            else [
                ("1/5  Region Capture & Copy Button", "PrintScreen • Drag region → click Copy"),
                ("2/5  Arrow Middle-Click Flip & Step Counter", "Click Arrow → Middle-Click flips direction"),
                ("3/5  Studio Beautify & Offline OCR Buttons", "Click ✨ for studio card • Click OCR for text"),
                ("4/5  Floating Drag & Drop Mini-Preview", "Grab preview thumbnail and drop straight into chat"),
                ("5/5  On-Screen Ruler, Magnifier & Protractor", "Ctrl+Alt+R • Ctrl+Alt+M • Ctrl+Alt+G • Ctrl+Alt+C"),
            ]
        )

        self.setWindowTitle(f"Видео-инструкция — {APP_NAME}" if is_ru else f"Video Guide — {APP_NAME}")
        self.setWindowIcon(create_app_icon(tokens.style, tokens.accent))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(670, 505)
        self.setStyleSheet(build_dialog_qss(tokens))

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        logo = QLabel(self)
        logo.setPixmap(create_app_pixmap(34, style=tokens.style, accent=tokens.accent))
        hdr.addWidget(logo)
        tcol = QVBoxLayout()
        tcol.setSpacing(1)
        self._title_lbl = QLabel("", self)
        self._title_lbl.setObjectName("Title")
        self._chip_lbl = QLabel("", self)
        self._chip_lbl.setObjectName("Muted")
        tcol.addWidget(self._title_lbl)
        tcol.addWidget(self._chip_lbl)
        hdr.addLayout(tcol)
        hdr.addStretch()
        root.addLayout(hdr)

        self._canvas = AnimatedDemoCanvas(tokens, is_ru=is_ru, parent=self)
        root.addWidget(self._canvas, 1)

        # Chapter jump pills + playback controls
        foot = QHBoxLayout()
        skip_btn = QPushButton("Пропустить" if is_ru else "Skip", self)
        skip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        skip_btn.clicked.connect(self.accept)
        foot.addWidget(skip_btn)

        self._pause_btn = QPushButton("⏸", self)
        self._pause_btn.setFixedWidth(36)
        self._pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pause_btn.clicked.connect(self._toggle_pause)
        foot.addWidget(self._pause_btn)

        foot.addStretch()

        self._chapter_btns: List[QPushButton] = []
        for i in range(5):
            cb = QPushButton(str(i + 1), self)
            cb.setFixedSize(30, 30)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.clicked.connect(lambda checked=False, idx=i: self._jump(idx))
            foot.addWidget(cb)
            self._chapter_btns.append(cb)

        foot.addStretch()

        self._next_btn = QPushButton("", self)
        self._next_btn.setObjectName("Primary")
        self._next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._next_btn.clicked.connect(self._next)
        foot.addWidget(self._next_btn)
        root.addLayout(foot)

        self._idx = 0
        self._sync()

    def _toggle_pause(self) -> None:
        paused = self._canvas.toggle_pause()
        self._pause_btn.setText("▶" if paused else "⏸")

    def _jump(self, idx: int) -> None:
        self._idx = idx
        self._sync()

    def _sync(self) -> None:
        is_ru = self._config.language == "ru"
        title, chip = self._titles[self._idx]
        self._title_lbl.setText(title)
        self._chip_lbl.setText(chip)
        self._canvas.set_scene(self._idx)
        for i, b in enumerate(self._chapter_btns):
            b.setObjectName("Primary" if i == self._idx else "")
            b.style().unpolish(b)
            b.style().polish(b)
        if self._idx >= len(self._titles) - 1:
            self._next_btn.setText("Готово ✓" if is_ru else "Done ✓")
        else:
            self._next_btn.setText("Далее →" if is_ru else "Next →")

    def _next(self) -> None:
        if self._idx < len(self._titles) - 1:
            self._idx += 1
            self._sync()
        else:
            self.accept()

    def closeEvent(self, event) -> None:
        self._canvas.stop()
        super().closeEvent(event)
