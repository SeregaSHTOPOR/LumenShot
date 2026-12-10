"""Lightweight, zero-idle multi-format screen region recorder.

Built-in formats (zero external dependencies on Windows 10/11):
- MP4  (H.264 via native Windows Media Foundation IMFSinkWriter, or ffmpeg if installed)
- GIF  (Adaptive-palette animated GIF via Pillow)
- WEBP (24-bit animated WebP via Pillow)
- APNG (Lossless animated PNG via Pillow)
- AVI  (Motion-JPEG AVI via lightweight pure-Python RIFF muxer)

Additional formats when system `ffmpeg` is available in PATH:
- WEBM (VP9)
- MKV  (H.264 Matroska)
"""

from __future__ import annotations

import ctypes
import io
import shutil
import struct
import subprocess
import tempfile
import uuid
from ctypes import HRESULT, POINTER, Structure, byref, c_int64, c_uint32, c_uint64, c_void_p, c_wchar_p, wintypes
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QBuffer, QIODevice, QObject, QRect, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .config import AppConfig
from .theme import build_toolbar_qss

BUILTIN_RECORD_FORMATS: Tuple[str, ...] = ("mp4", "gif", "webp", "apng", "avi")
FFMPEG_EXTRA_FORMATS: Tuple[str, ...] = ("webm", "mkv")


def get_available_record_formats() -> List[str]:
    fmts = list(BUILTIN_RECORD_FORMATS)
    if shutil.which("ffmpeg"):
        fmts.extend(FFMPEG_EXTRA_FORMATS)
    return fmts


def _exclude_from_capture(hwnd: int) -> None:
    try:
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        ctypes.windll.user32.SetWindowDisplayAffinity(wintypes.HWND(hwnd), WDA_EXCLUDEFROMCAPTURE)
    except Exception:
        pass


class _GUID(Structure):
    _fields_ = [
        ("Data1", c_uint32),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8),
    ]

    @classmethod
    def from_str(cls, text: str) -> "_GUID":
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


def _vcall(ptr: c_void_p, idx: int, restype, argtypes, *args):
    vtable = ctypes.cast(ptr, POINTER(POINTER(c_void_p)))[0]
    fn = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)(vtable[idx])
    return fn(ptr, *args)


def _pack_u64(hi: int, lo: int) -> int:
    return (int(hi) << 32) | (int(lo) & 0xFFFFFFFF)


def _encode_mp4_windows_mf(png_frames: List[bytes], fps: int, output_path: Path) -> Tuple[bool, str]:
    """Encode PNG frames into a standard H.264 MP4 using Windows Media Foundation (0 extra deps)."""
    from PIL import Image

    first = Image.open(io.BytesIO(png_frames[0])).convert("RGB")
    w = max(16, first.width & ~1)
    h = max(16, first.height & ~1)

    MF_VERSION = 0x00020070
    MFSTARTUP_NOSOCKET = 1
    MFMediaType_Video = _GUID.from_str("73646976-0000-0010-8000-00AA00389B71")
    MFVideoFormat_H264 = _GUID.from_str("34363248-0000-0010-8000-00AA00389B71")
    MFVideoFormat_RGB32 = _GUID.from_str("00000016-0000-0010-8000-00AA00389B71")
    MF_MT_MAJOR_TYPE = _GUID.from_str("48eba18e-f8c9-4687-bf11-0a74c9f96a8f")
    MF_MT_SUBTYPE = _GUID.from_str("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
    MF_MT_AVG_BITRATE = _GUID.from_str("20332624-fb0d-4d9e-bd0d-cbf6786c102e")
    MF_MT_INTERLACE_MODE = _GUID.from_str("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
    MF_MT_FRAME_SIZE = _GUID.from_str("1652c33d-d6b2-4012-b834-72030849a37d")
    MF_MT_FRAME_RATE = _GUID.from_str("c459a2e8-3d2c-4e44-b132-fee5156c7bb0")
    MF_MT_PIXEL_ASPECT_RATIO = _GUID.from_str("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")

    ole32 = ctypes.windll.ole32
    mfplat = ctypes.windll.mfplat
    mfrw = ctypes.windll.mfreadwrite

    co_hr = ole32.CoInitializeEx(None, 0)
    co_inited = co_hr in (0, 1)  # S_OK or S_FALSE
    mf_started = False
    writer = c_void_p()
    mt_out = c_void_p()
    mt_in = c_void_p()

    try:
        hr = mfplat.MFStartup(MF_VERSION, MFSTARTUP_NOSOCKET)
        if hr != 0:
            return False, f"MFStartup failed (0x{hr & 0xFFFFFFFF:08X})"
        mf_started = True

        output_path.parent.mkdir(parents=True, exist_ok=True)
        hr = mfrw.MFCreateSinkWriterFromURL(c_wchar_p(str(output_path)), None, None, byref(writer))
        if hr != 0:
            return False, f"MFCreateSinkWriterFromURL failed (0x{hr & 0xFFFFFFFF:08X})"

        bitrate = max(2_500_000, min(12_000_000, int(w * h * fps * 0.45)))

        if mfplat.MFCreateMediaType(byref(mt_out)) != 0:
            return False, "MFCreateMediaType(out) failed"
        # IMFAttributes: SetUINT32=21, SetUINT64=22, SetGUID=24
        for call_hr in (
            _vcall(mt_out, 24, HRESULT, [POINTER(_GUID), POINTER(_GUID)], byref(MF_MT_MAJOR_TYPE), byref(MFMediaType_Video)),
            _vcall(mt_out, 24, HRESULT, [POINTER(_GUID), POINTER(_GUID)], byref(MF_MT_SUBTYPE), byref(MFVideoFormat_H264)),
            _vcall(mt_out, 21, HRESULT, [POINTER(_GUID), c_uint32], byref(MF_MT_AVG_BITRATE), bitrate),
            _vcall(mt_out, 21, HRESULT, [POINTER(_GUID), c_uint32], byref(MF_MT_INTERLACE_MODE), 2),
            _vcall(mt_out, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_FRAME_SIZE), _pack_u64(w, h)),
            _vcall(mt_out, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_FRAME_RATE), _pack_u64(fps, 1)),
            _vcall(mt_out, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_PIXEL_ASPECT_RATIO), _pack_u64(1, 1)),
        ):
            if call_hr != 0:
                return False, f"Output media type error (0x{call_hr & 0xFFFFFFFF:08X})"

        stream_idx = c_uint32()
        # IMFSinkWriter: AddStream=3, SetInputMediaType=4, BeginWriting=5, WriteSample=6, Finalize=11
        hr = _vcall(writer, 3, HRESULT, [c_void_p, POINTER(c_uint32)], mt_out, byref(stream_idx))
        if hr != 0:
            return False, f"AddStream failed (0x{hr & 0xFFFFFFFF:08X})"

        if mfplat.MFCreateMediaType(byref(mt_in)) != 0:
            return False, "MFCreateMediaType(in) failed"
        for call_hr in (
            _vcall(mt_in, 24, HRESULT, [POINTER(_GUID), POINTER(_GUID)], byref(MF_MT_MAJOR_TYPE), byref(MFMediaType_Video)),
            _vcall(mt_in, 24, HRESULT, [POINTER(_GUID), POINTER(_GUID)], byref(MF_MT_SUBTYPE), byref(MFVideoFormat_RGB32)),
            _vcall(mt_in, 21, HRESULT, [POINTER(_GUID), c_uint32], byref(MF_MT_INTERLACE_MODE), 2),
            _vcall(mt_in, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_FRAME_SIZE), _pack_u64(w, h)),
            _vcall(mt_in, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_FRAME_RATE), _pack_u64(fps, 1)),
            _vcall(mt_in, 22, HRESULT, [POINTER(_GUID), c_uint64], byref(MF_MT_PIXEL_ASPECT_RATIO), _pack_u64(1, 1)),
        ):
            if call_hr != 0:
                return False, f"Input media type error (0x{call_hr & 0xFFFFFFFF:08X})"

        hr = _vcall(writer, 4, HRESULT, [c_uint32, c_void_p, c_void_p], stream_idx.value, mt_in, None)
        if hr != 0:
            return False, f"SetInputMediaType failed (0x{hr & 0xFFFFFFFF:08X})"

        hr = _vcall(writer, 5, HRESULT, [])
        if hr != 0:
            return False, f"BeginWriting failed (0x{hr & 0xFFFFFFFF:08X})"

        dur = 10_000_000 // max(1, fps)
        frame_bytes = w * h * 4

        for idx, raw in enumerate(png_frames):
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            if im.width != w or im.height != h:
                im = im.crop((0, 0, min(w, im.width), min(h, im.height)))
                if im.width != w or im.height != h:
                    padded = Image.new("RGB", (w, h), (0, 0, 0))
                    padded.paste(im, (0, 0))
                    im = padded
            # MFVideoFormat_RGB32 expects bottom-up BGRX rows
            bgrx = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRX")

            buf = c_void_p()
            sample = c_void_p()
            try:
                if mfplat.MFCreateMemoryBuffer(frame_bytes, byref(buf)) != 0:
                    return False, "MFCreateMemoryBuffer failed"
                pdata = c_void_p()
                if _vcall(buf, 3, HRESULT, [POINTER(c_void_p), c_void_p, c_void_p], byref(pdata), None, None) != 0:
                    return False, "Buffer Lock failed"
                ctypes.memmove(pdata, bgrx, frame_bytes)
                _vcall(buf, 4, HRESULT, [])
                _vcall(buf, 6, HRESULT, [c_uint32], frame_bytes)

                if mfplat.MFCreateSample(byref(sample)) != 0:
                    return False, "MFCreateSample failed"
                _vcall(sample, 42, HRESULT, [c_void_p], buf)
                _vcall(sample, 36, HRESULT, [c_int64], idx * dur)
                _vcall(sample, 38, HRESULT, [c_int64], dur)
                hr = _vcall(writer, 6, HRESULT, [c_uint32, c_void_p], stream_idx.value, sample)
                if hr != 0:
                    return False, f"WriteSample failed at frame {idx} (0x{hr & 0xFFFFFFFF:08X})"
            finally:
                if sample:
                    _vcall(sample, 2, c_uint32, [])
                if buf:
                    _vcall(buf, 2, c_uint32, [])

        hr = _vcall(writer, 11, HRESULT, [])
        if hr != 0:
            return False, f"Finalize failed (0x{hr & 0xFFFFFFFF:08X})"
        return True, str(output_path)
    finally:
        if mt_in:
            _vcall(mt_in, 2, c_uint32, [])
        if mt_out:
            _vcall(mt_out, 2, c_uint32, [])
        if writer:
            _vcall(writer, 2, c_uint32, [])
        if mf_started:
            mfplat.MFShutdown()
        if co_inited:
            ole32.CoUninitialize()


def _encode_mjpeg_avi(png_frames: List[bytes], fps: int, output_path: Path) -> Tuple[bool, str]:
    """Encode PNG frames into a standard Motion-JPEG AVI container (pure Python + Pillow)."""
    from PIL import Image

    jpegs: List[bytes] = []
    w = h = 0
    for raw in png_frames:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if w == 0:
            w, h = im.size
        elif im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.BILINEAR)
        jbuf = io.BytesIO()
        im.save(jbuf, format="JPEG", quality=88)
        jpegs.append(jbuf.getvalue())

    n_frames = len(jpegs)
    usec_per_frame = int(round(1_000_000 / max(1, fps)))
    max_frame_size = max(len(j) for j in jpegs)

    avih = struct.pack(
        "<14I",
        usec_per_frame,
        max_frame_size * fps,
        0,
        0x10,  # AVIF_HASINDEX
        n_frames,
        0,
        1,
        max_frame_size,
        w,
        h,
        0,
        0,
        0,
        0,
    )
    strh = struct.pack(
        "<4s4sIHHIIIIIIII4H",
        b"vids",
        b"MJPG",
        0,
        0,
        0,
        0,
        1,
        max(1, fps),
        0,
        n_frames,
        max_frame_size,
        0,
        0,
        0,
        0,
        w,
        h,
    )
    strf = struct.pack(
        "<IiiHH4sIiiII",
        40,
        w,
        h,
        1,
        24,
        b"MJPG",
        w * h * 3,
        0,
        0,
        0,
        0,
    )

    def _chunk(fourcc: bytes, payload: bytes) -> bytes:
        pad = b"\x00" if (len(payload) & 1) else b""
        return fourcc + struct.pack("<I", len(payload)) + payload + pad

    def _list(list_type: bytes, payload: bytes) -> bytes:
        return b"LIST" + struct.pack("<I", 4 + len(payload)) + list_type + payload

    strl = _list(b"strl", _chunk(b"strh", strh) + _chunk(b"strf", strf))
    hdrl = _list(b"hdrl", _chunk(b"avih", avih) + strl)

    movi_parts: List[bytes] = []
    idx_entries: List[bytes] = []
    offset = 4  # relative to 'movi'
    for jpg in jpegs:
        ch = _chunk(b"00dc", jpg)
        movi_parts.append(ch)
        idx_entries.append(struct.pack("<4sIII", b"00dc", 0x10, offset, len(jpg)))
        offset += len(ch)

    movi = _list(b"movi", b"".join(movi_parts))
    idx1 = _chunk(b"idx1", b"".join(idx_entries))
    body = b"AVI " + hdrl + movi + idx1
    riff = b"RIFF" + struct.pack("<I", len(body)) + body

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(riff)
    return True, str(output_path)


class _RecordingBorder(QWidget):
    """Click-through dashed crimson frame showing the active recording region."""

    def __init__(self, region_global: QRect) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(region_global.adjusted(-3, -3, 3, 3))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        _exclude_from_capture(int(self.winId()))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor("#EF4444"), 2.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()


class _EncodeWorker(QThread):
    """Encodes recorded frames into MP4 / GIF / WebP / APNG / AVI / WebM / MKV off the UI thread."""

    finished_encode = Signal(bool, str)

    def __init__(self, png_frames: List[bytes], fps: int, output_path: Path, fmt: str) -> None:
        super().__init__()
        self._frames = png_frames
        self._fps = max(1, fps)
        self._output = output_path
        self._fmt = fmt.lower()

    def run(self) -> None:
        try:
            if not self._frames:
                self.finished_encode.emit(False, "Нет записанных кадров")
                return

            fmt = self._fmt
            ffmpeg = shutil.which("ffmpeg")

            if fmt == "mp4":
                if ffmpeg:
                    ok, msg = self._encode_ffmpeg(ffmpeg, "mp4")
                else:
                    ok, msg = _encode_mp4_windows_mf(self._frames, self._fps, self._output)
            elif fmt == "webp":
                ok, msg = self._encode_webp()
            elif fmt == "apng":
                ok, msg = self._encode_apng()
            elif fmt == "avi":
                ok, msg = _encode_mjpeg_avi(self._frames, self._fps, self._output)
            elif fmt in ("webm", "mkv"):
                if ffmpeg:
                    ok, msg = self._encode_ffmpeg(ffmpeg, fmt)
                else:
                    self._output = self._output.with_suffix(".mp4")
                    ok, msg = _encode_mp4_windows_mf(self._frames, self._fps, self._output)
            else:
                ok, msg = self._encode_gif()

            self._frames.clear()
            self.finished_encode.emit(ok, msg)
        except Exception as exc:
            self._frames.clear()
            self.finished_encode.emit(False, f"Ошибка кодирования: {exc}")

    def _encode_gif(self) -> Tuple[bool, str]:
        from PIL import Image

        pil_frames = []
        for raw in self._frames:
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            pil_frames.append(im.quantize(colors=128, method=Image.Quantize.MEDIANCUT))

        duration_ms = max(30, int(round(1000 / self._fps)))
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

    def _encode_webp(self) -> Tuple[bool, str]:
        from PIL import Image

        pil_frames = [Image.open(io.BytesIO(raw)).convert("RGB") for raw in self._frames]
        duration_ms = max(30, int(round(1000 / self._fps)))
        self._output.parent.mkdir(parents=True, exist_ok=True)
        pil_frames[0].save(
            str(self._output),
            format="WEBP",
            save_all=True,
            append_images=pil_frames[1:],
            duration=duration_ms,
            loop=0,
            quality=82,
            method=4,
        )
        return True, str(self._output)

    def _encode_apng(self) -> Tuple[bool, str]:
        from PIL import Image

        pil_frames = [Image.open(io.BytesIO(raw)).convert("RGB") for raw in self._frames]
        duration_ms = max(30, int(round(1000 / self._fps)))
        self._output.parent.mkdir(parents=True, exist_ok=True)
        pil_frames[0].save(
            str(self._output),
            format="PNG",
            save_all=True,
            append_images=pil_frames[1:],
            duration=duration_ms,
            loop=0,
        )
        return True, str(self._output)

    def _encode_ffmpeg(self, ffmpeg: str, fmt: str) -> Tuple[bool, str]:
        with tempfile.TemporaryDirectory(prefix="lumenshot_rec_") as tmp:
            tmp_dir = Path(tmp)
            for idx, raw in enumerate(self._frames):
                (tmp_dir / f"f_{idx:05d}.png").write_bytes(raw)
            self._output.parent.mkdir(parents=True, exist_ok=True)
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

            if fmt == "webm":
                codec_args = ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-deadline", "realtime"]
            else:
                codec_args = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast"]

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
                    *codec_args,
                    str(self._output),
                ],
                capture_output=True,
                timeout=90,
                creationflags=creationflags,
            )
            if proc.returncode != 0:
                return False, f"Ошибка ffmpeg при сохранении {fmt.upper()}"
            return True, str(self._output)


class RegionRecorder(QObject):
    """Manages active recording of a screen region; zero timers/RAM when inactive."""

    recording_finished = Signal(bool, str)

    MAX_SECONDS = 60

    def __init__(self, region_global: QRect, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._region = QRect(region_global)
        self._config = config
        self._available_fmts = get_available_record_formats()
        pref = (getattr(config, "record_format", "mp4") or "mp4").lower()
        self._fmt = pref if pref in self._available_fmts else self._available_fmts[0]
        self._fps = max(8, min(30, int(getattr(config, "record_fps", 15) or 15)))
        self._frames: List[bytes] = []
        self._elapsed_ms = 0
        self._worker: Optional[_EncodeWorker] = None

        self._border = _RecordingBorder(self._region)
        self._bar = self._build_control_bar()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._capture_frame)

    def _build_control_bar(self) -> QFrame:
        tokens = self._config.theme()
        bar = QFrame(None)
        bar.setObjectName("FloatingBar")
        bar.setStyleSheet(build_toolbar_qss(tokens))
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

        self._time_lbl = QLabel("● REC 00:00", bar)
        self._time_lbl.setStyleSheet("color: #F87171; font-weight: 700; font-size: 12px;")
        lay.addWidget(self._time_lbl)

        self._fmt_btn = QPushButton(self._fmt.upper(), bar)
        self._fmt_btn.setToolTip(
            f"Нажмите для смены формата ({' / '.join(f.upper() for f in self._available_fmts)})"
        )
        self._fmt_btn.setFixedHeight(26)
        self._fmt_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fmt_btn.clicked.connect(self._cycle_fmt)
        lay.addWidget(self._fmt_btn)

        stop_btn = QPushButton("■ Стоп", bar)
        stop_btn.setObjectName("PrimaryAction")
        stop_btn.setFixedHeight(26)
        stop_btn.setStyleSheet(
            "background-color: #EF4444; color: #FFFFFF; border: 1px solid rgba(252,165,165,0.45); "
            "border-radius: 7px; padding: 2px 10px; font-weight: 700;"
        )
        stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        stop_btn.clicked.connect(self.stop_and_save)
        lay.addWidget(stop_btn)

        cancel_btn = QPushButton("✕", bar)
        cancel_btn.setToolTip("Отменить запись")
        cancel_btn.setFixedSize(26, 26)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.cancel)
        lay.addWidget(cancel_btn)

        bar.adjustSize()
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

    def _cycle_fmt(self) -> None:
        idx = self._available_fmts.index(self._fmt) if self._fmt in self._available_fmts else 0
        self._fmt = self._available_fmts[(idx + 1) % len(self._available_fmts)]
        self._fmt_btn.setText(self._fmt.upper())

    def start(self) -> None:
        self._border.show()
        self._bar.show()
        self._bar.raise_()
        interval = max(33, int(round(1000 / self._fps)))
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
        max_w = 1920 if self._fmt in ("mp4", "avi", "webm", "mkv") else 1280
        if img.width() > max_w:
            img = img.scaledToWidth(max_w, Qt.TransformationMode.SmoothTransformation)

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
        ext = "png" if self._fmt == "apng" else self._fmt
        out_path = save_dir / f"{prefix}_REC_{stamp}.{ext}"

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
