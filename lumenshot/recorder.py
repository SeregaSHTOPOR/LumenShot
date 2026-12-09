"""Lightweight, zero-idle GIF / MP4 screen region recorder."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QBuffer, QIODevice, QObject, QRect, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .config import AppConfig

REC_BAR_QSS = """
QFrame#RecBar {
    background-color: rgba(18, 22, 34, 242);
    border: 1px solid rgba(248, 113, 113, 0.55);
    border-radius: 12px;
}
QLabel {
    color: #F8FAFC;
    font-family: "Segoe UI";
    font-size: 12px;
    font-weight: 600;
}
QPushButton {
    background-color: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 7px;
    color: #F1F5F9;
    padding: 4px 10px;
    font-family: "Segoe UI";
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.18);
}
QPushButton#StopBtn {
    background-color: #EF4444;
    border: 1px solid rgba(252, 165, 165, 0.45);
    color: #FFFFFF;
}
QPushButton#StopBtn:hover {
    background-color: #DC2626;
}
"""


class _RecordingBorder(QWidget):
    """Click-through dashed crimson frame showing the active recording region."""

    def __init__(self, region_global: QRect) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(region_global.adjusted(-3, -3, 3, 3))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor("#EF4444"), 2.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()


class _EncodeWorker(QThread):
    """Encodes recorded frames to GIF (Pillow) or MP4 (system ffmpeg) off the UI thread."""

    finished_encode = Signal(bool, str)

    def __init__(self, png_frames: List[bytes], fps: int, output_path: Path, fmt: str) -> None:
        super().__init__()
        self._frames = png_frames
        self._fps = fps
        self._output = output_path
        self._fmt = fmt

    def run(self) -> None:
        try:
            if not self._frames:
                self.finished_encode.emit(False, "Нет записанных кадров")
                return

            if self._fmt == "mp4":
                ffmpeg = shutil.which("ffmpeg")
                if ffmpeg:
                    ok, msg = self._encode_mp4(ffmpeg)
                    self._frames.clear()
                    self.finished_encode.emit(ok, msg)
                    return
                # Fallback to GIF if ffmpeg is absent
                self._output = self._output.with_suffix(".gif")

            ok, msg = self._encode_gif()
            self._frames.clear()
            self.finished_encode.emit(ok, msg)
        except Exception as exc:
            self._frames.clear()
            self.finished_encode.emit(False, f"Ошибка кодирования: {exc}")

    def _encode_gif(self) -> tuple[bool, str]:
        import io
        from PIL import Image

        pil_frames = []
        for raw in self._frames:
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            # Adaptive palette keeps GIF crisp & compact
            pil_frames.append(im.quantize(colors=128, method=Image.Quantize.MEDIANCUT))

        duration_ms = max(40, int(round(1000 / max(1, self._fps))))
        self._output.parent.mkdir(parents=True, exist_ok=True)
        pil_frames[0].save(
            str(self._output),
            save_all=True,
            append_images=pil_frames[1:],
            optimize=True,
            duration=duration_ms,
            loop=0,
        )
        return True, str(self._output)

    def _encode_mp4(self, ffmpeg: str) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory(prefix="lumenshot_rec_") as tmp:
            tmp_dir = Path(tmp)
            for idx, raw in enumerate(self._frames):
                (tmp_dir / f"f_{idx:05d}.png").write_bytes(raw)
            self._output.parent.mkdir(parents=True, exist_ok=True)
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            proc = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    str(self._fps),
                    "-i",
                    str(tmp_dir / "f_%05d.png"),
                    "-vf",
                    "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-preset",
                    "veryfast",
                    str(self._output),
                ],
                capture_output=True,
                timeout=60,
                creationflags=creationflags,
            )
            if proc.returncode != 0:
                return False, "Ошибка ffmpeg при сохранении MP4"
            return True, str(self._output)


class RegionRecorder(QObject):
    """Manages active recording of a screen region; zero timers/RAM when inactive."""

    recording_finished = Signal(bool, str)

    MAX_SECONDS = 45

    def __init__(self, region_global: QRect, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._region = QRect(region_global)
        self._config = config
        self._has_ffmpeg = bool(shutil.which("ffmpeg"))
        self._fmt = "gif"
        self._fps = 12
        self._frames: List[bytes] = []
        self._elapsed_ms = 0
        self._worker: Optional[_EncodeWorker] = None

        self._border = _RecordingBorder(self._region)
        self._bar = self._build_control_bar()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._capture_frame)

    def _build_control_bar(self) -> QFrame:
        bar = QFrame(None)
        bar.setObjectName("RecBar")
        bar.setStyleSheet(REC_BAR_QSS)
        bar.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        bar.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(8)

        self._time_lbl = QLabel("● REC 00:00", bar)
        self._time_lbl.setStyleSheet("color: #F87171; font-weight: 700;")
        lay.addWidget(self._time_lbl)

        self._fmt_btn = QPushButton("GIF", bar)
        self._fmt_btn.setToolTip(
            "Переключить формат (GIF / MP4)" if self._has_ffmpeg else "Формат GIF (установите ffmpeg для MP4)"
        )
        self._fmt_btn.setEnabled(self._has_ffmpeg)
        self._fmt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fmt_btn.clicked.connect(self._toggle_fmt)
        lay.addWidget(self._fmt_btn)

        stop_btn = QPushButton("■ Стоп", bar)
        stop_btn.setObjectName("StopBtn")
        stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        stop_btn.clicked.connect(self.stop_and_save)
        lay.addWidget(stop_btn)

        cancel_btn = QPushButton("✕", bar)
        cancel_btn.setToolTip("Отменить запись")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.cancel)
        lay.addWidget(cancel_btn)

        bar.adjustSize()
        # Position cleanly below or above region
        bx = self._region.center().x() - bar.width() // 2
        by = self._region.bottom() + 10
        screen = QGuiApplication.screenAt(self._region.center()) or QGuiApplication.primaryScreen()
        if screen:
            sg = screen.availableGeometry()
            if by + bar.height() > sg.bottom() - 6:
                by = self._region.top() - bar.height() - 10
            bx = max(sg.left() + 8, min(sg.right() - bar.width() - 8, bx))
            by = max(sg.top() + 8, min(sg.bottom() - bar.height() - 8, by))
        bar.move(bx, by)
        return bar

    def _toggle_fmt(self) -> None:
        if not self._has_ffmpeg:
            return
        self._fmt = "mp4" if self._fmt == "gif" else "gif"
        self._fmt_btn.setText(self._fmt.upper())

    def start(self) -> None:
        self._border.show()
        self._bar.show()
        self._bar.raise_()
        interval = max(50, int(round(1000 / self._fps)))
        self._capture_frame()
        self._timer.start(interval)

    def _capture_frame(self) -> None:
        screen = QGuiApplication.screenAt(self._region.center()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        sg = screen.geometry()
        rel_x = self._region.x() - sg.x()
        rel_y = self._region.y() - sg.y()
        pm = screen.grabWindow(0, rel_x, rel_y, self._region.width(), self._region.height())
        if pm.isNull():
            return

        img: QImage = pm.toImage()
        # Cap frame width at 1280px to keep GIF encoding fast & memory tiny on 4K/HiDPI screens
        if img.width() > 1280:
            img = img.scaledToWidth(1280, Qt.TransformationMode.SmoothTransformation)

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        self._frames.append(bytes(buf.data()))
        buf.close()

        self._elapsed_ms += int(round(1000 / self._fps))
        secs = self._elapsed_ms // 1000
        self._time_lbl.setText(f"● REC {secs // 60:02d}:{secs % 60:02d}")

        if secs >= self.MAX_SECONDS:
            self.stop_and_save()

    def stop_and_save(self) -> None:
        self._timer.stop()
        self._border.close()
        self._bar.close()

        save_dir = self._config.ensure_save_dir()
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        prefix = self._config.filename_prefix or "LumenShot"
        out_path = save_dir / f"{prefix}_REC_{stamp}.{self._fmt}"

        frames = self._frames
        self._frames = []
        self._worker = _EncodeWorker(frames, self._fps, out_path, self._fmt)
        self._worker.finished_encode.connect(self._on_encoded)
        self._worker.start()

    def _on_encoded(self, ok: bool, msg: str) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        self.recording_finished.emit(ok, msg)

    def cancel(self) -> None:
        self._timer.stop()
        self._frames.clear()
        self._border.close()
        self._bar.close()
        self.recording_finished.emit(False, "Запись отменена")
