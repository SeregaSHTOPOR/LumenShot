"""Configuration management for LumenShot."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List

from .theme import ThemeTokens, get_theme_tokens


def get_config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata)
    else:
        base = Path.home() / ".config"
    config_dir = base / "LumenShot"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_default_save_dir() -> str:
    pictures = Path.home() / "Pictures" / "LumenShot"
    return str(pictures)


@dataclass
class AppConfig:
    # Language & Appearance
    language: str = "ru"
    ui_style: str = "modern"  # "modern" | "glass" | "skeuo" | "cyberpunk" | "steampunk"
    accent_color: str = "#6366F1"
    tool_opacity: int = 92  # 35..100

    # Hotkeys
    hotkey_region: str = "PrintScreen"
    hotkey_fullscreen: str = "Ctrl+Shift+PrintScreen"
    hotkey_window: str = "Alt+PrintScreen"
    hotkey_repeat_region: str = "Ctrl+Shift+R"
    hotkey_ruler: str = "Ctrl+Alt+R"
    hotkey_magnifier: str = "Ctrl+Alt+M"
    hotkey_protractor: str = "Ctrl+Alt+G"
    hotkey_color_picker: str = "Ctrl+Alt+C"

    # Behavior & Feature Toggles (every capability can be turned ON/OFF)
    autostart: bool = False
    tray_click_action: str = "capture"  # "capture" | "settings"
    show_magnifier: bool = True
    show_notifications: bool = True
    copy_on_quick_save: bool = True
    copy_as_file_on_quick_save: bool = False
    show_hint_pill: bool = True
    smart_window_snap: bool = True

    enable_quick_preview: bool = True
    enable_beautify: bool = True
    enable_ocr: bool = True
    enable_qr: bool = True
    enable_recorder: bool = True
    enable_scrolling: bool = True
    enable_pin: bool = True
    enable_history: bool = True
    enable_screen_tools: bool = True
    enable_watermark: bool = False

    # Watermark settings
    watermark_text: str = "LumenShot"
    watermark_position: str = "bottom-right"  # bottom-right | bottom-left | top-right | top-left | center
    watermark_opacity: int = 45  # 10..100

    # Saving
    save_dir: str = field(default_factory=get_default_save_dir)
    image_format: str = "PNG"  # "PNG" | "JPEG" | "WEBP"
    jpeg_quality: int = 92
    filename_prefix: str = "LumenShot"
    record_format: str = "mp4"  # "mp4" | "gif" | "webp" | "apng" | "avi" | "webm" | "mkv"
    record_fps: int = 15  # 10..30

    # Drawing defaults
    last_color: str = "#FF3B5C"
    last_stroke_width: int = 4
    last_font_size: int = 20
    beautify_preset: str = "indigo"
    beautify_padding: int = 44
    beautify_radius: int = 14
    beautify_shadow: int = 75
    last_region: List[int] = field(default_factory=list)
    recent_colors: List[str] = field(default_factory=list)

    def theme(self) -> ThemeTokens:
        return get_theme_tokens(self.ui_style, self.accent_color, self.tool_opacity)

    @classmethod
    def config_path(cls) -> Path:
        return get_config_dir() / "config.json"

    @classmethod
    def load(cls) -> "AppConfig":
        path = cls.config_path()
        if not path.exists():
            cfg = cls()
            cfg.save()
            return cfg
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            defaults = asdict(cls())
            filtered = {k: data.get(k, v) for k, v in defaults.items()}
            return cls(**filtered)
        except Exception:
            cfg = cls()
            cfg.save()
            return cfg

    def save(self) -> None:
        path = self.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def ensure_save_dir(self) -> Path:
        target = Path(self.save_dir or get_default_save_dir())
        target.mkdir(parents=True, exist_ok=True)
        return target
