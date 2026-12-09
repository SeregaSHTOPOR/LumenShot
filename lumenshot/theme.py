"""Theme & visual style engine for LumenShot.

Supports 5 complete visual styles across every UI element:
- modern     : Modern Dark Fluent
- glass      : Liquid Glass (macOS / iOS 26 translucent glass)
- skeuo      : Skeuomorphism (tactile embossed bevels & metallic gradients)
- cyberpunk  : Cyberpunk (neon night, angular tech borders, electric glow)
- steampunk  : Steampunk (vintage brass gears, copper rivets, warm mahogany & parchment)

Plus 20 curated accent colors and global tool opacity control.
Zero idle overhead: pure lightweight stylesheet & token generator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from PySide6.QtGui import QColor

# 20 curated accent colors: (key, display_name_en, hex)
ACCENT_COLORS: List[Tuple[str, str, str]] = [
    ("indigo", "Indigo", "#6366F1"),
    ("violet", "Violet", "#8B5CF6"),
    ("purple", "Purple", "#A855F7"),
    ("fuchsia", "Fuchsia", "#D946EF"),
    ("pink", "Neon Pink", "#EC4899"),
    ("rose", "Rose", "#F43F5E"),
    ("crimson", "Crimson", "#EF4444"),
    ("coral", "Coral", "#FB7185"),
    ("orange", "Sunset Orange", "#F97316"),
    ("amber", "Furnace Amber", "#F59E0B"),
    ("gold", "Brass Gold", "#EAB308"),
    ("lime", "Electric Lime", "#84CC16"),
    ("emerald", "Emerald", "#10B981"),
    ("mint", "Mint", "#34D399"),
    ("teal", "Teal", "#14B8A6"),
    ("cyan", "Cyber Cyan", "#06B6D4"),
    ("sky", "Ice Sky", "#38BDF8"),
    ("blue", "Electric Blue", "#3B82F6"),
    ("copper", "Frost Copper", "#C27803"),
    ("silver", "Frost Silver", "#94A3B8"),
]

STYLE_KEYS: List[str] = ["modern", "glass", "skeuo", "cyberpunk", "steampunk"]


@dataclass(frozen=True)
class ThemeTokens:
    style: str
    accent: str
    accent_hover: str
    accent_soft: str
    bg: str
    surface: str
    surface_alt: str
    card_bg: str
    input_bg: str
    text: str
    muted: str
    border: str
    radius: int
    btn_radius: int
    font_family: str
    toolbar_bg_rgba: Tuple[int, int, int]
    tool_opacity: int  # 35..100


def _hex_to_rgb(hx: str) -> Tuple[int, int, int]:
    c = QColor(hx)
    if not c.isValid():
        c = QColor("#6366F1")
    return c.red(), c.green(), c.blue()


def _shift_hex(hx: str, factor: float) -> str:
    c = QColor(hx)
    if not c.isValid():
        c = QColor("#6366F1")
    c = c.lighter(int(factor * 100)) if factor > 1.0 else c.darker(int((1.0 / max(0.2, factor)) * 100))
    return c.name()


def get_theme_tokens(style: str = "modern", accent_hex: str = "#6366F1", tool_opacity: int = 92) -> ThemeTokens:
    st = style if style in STYLE_KEYS else "modern"
    acc = accent_hex if QColor(accent_hex).isValid() else "#6366F1"
    r, g, b = _hex_to_rgb(acc)
    acc_hover = _shift_hex(acc, 0.88)
    acc_soft = f"rgba({r}, {g}, {b}, 0.24)"
    op = max(35, min(100, int(tool_opacity)))

    if st == "glass":
        return ThemeTokens(
            style=st,
            accent=acc,
            accent_hover=acc_hover,
            accent_soft=f"rgba({r}, {g}, {b}, 0.30)",
            bg="#121826",
            surface="rgba(30, 41, 66, 0.72)",
            surface_alt="rgba(255, 255, 255, 0.10)",
            card_bg="rgba(255, 255, 255, 0.08)",
            input_bg="rgba(15, 23, 42, 0.55)",
            text="#F8FAFC",
            muted="#CBD5E1",
            border="rgba(255, 255, 255, 0.26)",
            radius=16,
            btn_radius=12,
            font_family="Segoe UI",
            toolbar_bg_rgba=(28, 38, 60),
            tool_opacity=op,
        )

    if st == "skeuo":
        return ThemeTokens(
            style=st,
            accent=acc,
            accent_hover=acc_hover,
            accent_soft=acc_soft,
            bg="#262930",
            surface="#323640",
            surface_alt="#3D424E",
            card_bg="#2B2F38",
            input_bg="#1C1F26",
            text="#F1F5F9",
            muted="#B0B8C5",
            border="#525866",
            radius=10,
            btn_radius=8,
            font_family="Segoe UI",
            toolbar_bg_rgba=(44, 48, 58),
            tool_opacity=op,
        )

    if st == "cyberpunk":
        return ThemeTokens(
            style=st,
            accent=acc,
            accent_hover=acc_hover,
            accent_soft=f"rgba({r}, {g}, {b}, 0.28)",
            bg="#070812",
            surface="#0D1022",
            surface_alt="#151936",
            card_bg="#0B0E1D",
            input_bg="#05060D",
            text="#F0F9FF",
            muted="#7DD3FC",
            border=f"rgba({r}, {g}, {b}, 0.75)",
            radius=3,
            btn_radius=2,
            font_family="Consolas",
            toolbar_bg_rgba=(10, 12, 26),
            tool_opacity=op,
        )

    if st == "steampunk":
        return ThemeTokens(
            style=st,
            accent=acc,
            accent_hover=acc_hover,
            accent_soft=f"rgba({r}, {g}, {b}, 0.28)",
            bg="#1A1410",
            surface="#251C16",
            surface_alt="#32261D",
            card_bg="#211812",
            input_bg="#130E0B",
            text="#F6EAD7",
            muted="#C4A882",
            border="rgba(217, 155, 67, 0.65)",
            radius=7,
            btn_radius=6,
            font_family="Georgia",
            toolbar_bg_rgba=(34, 24, 17),
            tool_opacity=op,
        )

    # Default: modern
    return ThemeTokens(
        style="modern",
        accent=acc,
        accent_hover=acc_hover,
        accent_soft=acc_soft,
        bg="#0F131E",
        surface="#151B2B",
        surface_alt="#1D253A",
        card_bg="rgba(255, 255, 255, 0.03)",
        input_bg="#0B0F19",
        text="#E2E8F0",
        muted="#94A3B8",
        border="rgba(255, 255, 255, 0.12)",
        radius=12,
        btn_radius=8,
        font_family="Segoe UI",
        toolbar_bg_rgba=(18, 22, 34),
        tool_opacity=op,
    )


def build_dialog_qss(tokens: ThemeTokens) -> str:
    """Generate a deeply distinct QSS stylesheet for all 5 styles across every window."""
    t = tokens
    r, g, b = _hex_to_rgb(t.accent)
    acc_lt = _shift_hex(t.accent, 1.22)
    acc_dk = _shift_hex(t.accent, 0.72)

    extra_style = ""

    if t.style == "skeuo":
        root_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #353942, stop:0.5 #282B33, stop:1 #1F2229)"
        pane_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3C414D, stop:0.06 #313540, stop:1 #262A33)"
        card_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2A2E37, stop:1 #22262E)"
        btn_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #555C6B, stop:0.48 #3F4552, stop:0.52 #353A46, stop:1 #2C303B)"
        btn_hover = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #626A7B, stop:0.5 #474E5D, stop:1 #343945)"
        pri_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {acc_lt}, stop:0.48 {t.accent}, stop:0.52 {acc_dk}, stop:1 {_shift_hex(t.accent, 0.62)})"
        extra_style = f"""
QPushButton {{
    border-top: 1.5px solid rgba(255, 255, 255, 0.34);
    border-left: 1px solid rgba(255, 255, 255, 0.16);
    border-right: 1px solid rgba(0, 0, 0, 0.45);
    border-bottom: 2px solid rgba(0, 0, 0, 0.65);
}}
QPushButton:pressed {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #232730, stop:1 #363B47);
    border-top: 2px solid rgba(0, 0, 0, 0.65);
    border-bottom: 1px solid rgba(255, 255, 255, 0.22);
    padding-top: 8px;
}}
QLineEdit, QComboBox, QPlainTextEdit {{
    border-top: 2px solid rgba(0, 0, 0, 0.72);
    border-left: 1px solid rgba(0, 0, 0, 0.55);
    border-bottom: 1px solid rgba(255, 255, 255, 0.20);
    border-right: 1px solid rgba(255, 255, 255, 0.12);
}}
QFrame#Card, QFrame#HistoryCard {{
    border-top: 1.5px solid rgba(255, 255, 255, 0.18);
    border-bottom: 2px solid rgba(0, 0, 0, 0.60);
}}
"""
    elif t.style == "glass":
        root_bg = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #172038, stop:0.5 #101729, stop:1 #1B1834)"
        pane_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.16), stop:0.15 rgba(255,255,255,0.09), stop:1 rgba(255,255,255,0.05))"
        card_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.14), stop:1 rgba(255,255,255,0.05))"
        btn_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.24), stop:0.5 rgba(255,255,255,0.12), stop:1 rgba(255,255,255,0.08))"
        btn_hover = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.34), stop:1 rgba(255,255,255,0.16))"
        pri_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba({min(255,r+40)},{min(255,g+40)},{min(255,b+40)},0.92), stop:0.55 rgba({r},{g},{b},0.88), stop:1 {acc_dk})"
        extra_style = """
QPushButton {
    border-top: 1.5px solid rgba(255, 255, 255, 0.55);
    border-left: 1px solid rgba(255, 255, 255, 0.28);
    border-right: 1px solid rgba(255, 255, 255, 0.16);
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}
QTabWidget::pane, QFrame#Card, QFrame#HistoryCard {
    border-top: 1.5px solid rgba(255, 255, 255, 0.42);
    border-left: 1px solid rgba(255, 255, 255, 0.22);
    border-right: 1px solid rgba(255, 255, 255, 0.14);
    border-bottom: 1px solid rgba(255, 255, 255, 0.10);
}
"""
    elif t.style == "cyberpunk":
        root_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #060711, stop:0.5 #0B0D1F, stop:1 #13071B)"
        pane_bg = "#0A0D1E"
        card_bg = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(20, 24, 52, 0.95), stop:1 rgba(10, 12, 26, 0.95))"
        btn_bg = "#10142C"
        btn_hover = f"rgba({r}, {g}, {b}, 0.28)"
        pri_bg = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t.accent}, stop:1 #EC4899)"
        extra_style = f"""
QFrame#Card, QFrame#HistoryCard {{
    border: 1px solid rgba({r}, {g}, {b}, 0.55);
    border-left: 3px solid {t.accent};
}}
QTabWidget::pane {{
    border: 1.5px solid rgba({r}, {g}, {b}, 0.72);
    border-top: 2px solid #FCEE0A;
}}
QPushButton {{
    border: 1px solid rgba({r}, {g}, {b}, 0.65);
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}
QPushButton#Primary {{
    border: 1.5px solid #FCEE0A;
    color: #FFFFFF;
}}
QLabel#Title {{
    color: #FCEE0A;
    letter-spacing: 1px;
}}
"""
    elif t.style == "steampunk":
        root_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #231811, stop:0.5 #1A120C, stop:1 #120C08)"
        pane_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2E2016, stop:1 #1E140E)"
        card_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #291C13, stop:1 #1D130D)"
        btn_bg = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #6E4B28, stop:0.45 #4A3018, stop:1 #2B1B0D)"
        btn_hover = "qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #8C6134, stop:0.5 #5E3D1F, stop:1 #3A2512)"
        pri_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F5C26B, stop:0.45 {t.accent}, stop:1 #6B3B0A)"
        extra_style = """
QPushButton {
    border-top: 1.5px solid #F5C26B;
    border-left: 1px solid #B47A32;
    border-right: 1px solid #6E4518;
    border-bottom: 2px solid #3D230A;
    color: #FDF3E1;
}
QTabWidget::pane, QFrame#Card, QFrame#HistoryCard {
    border: 1.5px solid #A87332;
    border-top: 2px solid #E5B45C;
}
QLabel#Title {
    color: #F5C26B;
}
"""
    else:
        root_bg = t.bg
        pane_bg = t.surface
        card_bg = t.card_bg
        btn_bg = "rgba(255, 255, 255, 0.07)"
        btn_hover = "rgba(255, 255, 255, 0.14)"
        pri_bg = t.accent

    return f"""
QDialog, QWidget#ThemedRoot {{
    background: {root_bg};
    color: {t.text};
    font-family: "{t.font_family}";
    font-size: 13px;
}}
QLabel {{
    color: {t.text};
}}
QLabel#Muted {{
    color: {t.muted};
    font-size: 12px;
}}
QLabel#Title {{
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
}}
QLabel#Badge {{
    background-color: {t.accent_soft};
    color: {t.accent};
    border: 1px solid rgba({r}, {g}, {b}, 0.55);
    border-radius: {max(4, t.btn_radius)}px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}}
QTabWidget::pane {{
    background: {pane_bg};
    border: 1px solid {t.border};
    border-radius: {t.radius}px;
    padding: 12px;
    margin-top: 6px;
}}
QTabBar::tab {{
    background-color: transparent;
    color: {t.muted};
    padding: 7px 14px;
    margin-right: 4px;
    border-radius: {t.btn_radius}px;
    font-weight: 600;
}}
QTabBar::tab:hover {{
    background-color: rgba(255, 255, 255, 0.08);
    color: {t.text};
}}
QTabBar::tab:selected {{
    background: {pri_bg};
    color: #FFFFFF;
}}
QFrame#Card, QFrame#HistoryCard {{
    background: {card_bg};
    border: 1px solid {t.border};
    border-radius: {t.radius - 2}px;
}}
QFrame#HistoryCard:hover {{
    border: 1.5px solid {t.accent};
}}
QLabel#ThumbBox {{
    background-color: {t.input_bg};
    border-radius: {max(4, t.btn_radius - 2)}px;
}}
QLineEdit, QComboBox, QPlainTextEdit {{
    background-color: {t.input_bg};
    border: 1px solid {t.border};
    border-radius: {t.btn_radius}px;
    padding: 6px 10px;
    color: {t.text};
    selection-background-color: {t.accent};
}}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border: 1.5px solid {t.accent};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: {t.bg};
    border: 1px solid {t.border};
    color: {t.text};
    selection-background-color: {t.accent};
}}
QPushButton {{
    background: {btn_bg};
    border: 1px solid {t.border};
    border-radius: {t.btn_radius}px;
    color: {t.text};
    padding: 7px 14px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {btn_hover};
    border: 1px solid rgba({r}, {g}, {b}, 0.65);
}}
QPushButton:disabled {{
    color: #64748B;
    background: rgba(255, 255, 255, 0.03);
}}
QPushButton#Primary {{
    background: {pri_bg};
    border: 1px solid rgba({r}, {g}, {b}, 0.75);
    color: #FFFFFF;
}}
QPushButton#Primary:hover {{
    background: {t.accent_hover};
}}
QPushButton#Danger:hover {{
    background-color: rgba(239, 68, 68, 0.25);
    border: 1px solid rgba(248, 113, 113, 0.55);
    color: #FCA5A5;
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: {t.input_bg};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #FFFFFF;
    border: 2px solid {t.accent};
    width: 15px;
    height: 15px;
    margin: -5px 0;
    border-radius: 7px;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QWidget#GridContainer {{
    background: transparent;
}}
{extra_style}
"""


def build_menu_qss(tokens: ThemeTokens) -> str:
    t = tokens
    return f"""
QMenu {{
    background-color: {t.bg};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: {t.radius}px;
    padding: 6px;
    font-family: "{t.font_family}";
    font-size: 13px;
}}
QMenu::item {{
    padding: 7px 22px 7px 14px;
    border-radius: {max(3, t.btn_radius - 2)}px;
}}
QMenu::item:selected {{
    background-color: {t.accent};
    color: #FFFFFF;
}}
QMenu::separator {{
    height: 1px;
    background: {t.border};
    margin: 5px 8px;
}}
"""


def build_toolbar_qss(tokens: ThemeTokens) -> str:
    t = tokens
    ar, ag, ab = _hex_to_rgb(t.accent)
    br, bg, bb = t.toolbar_bg_rgba
    alpha = max(90, min(250, int(round(255 * (t.tool_opacity / 100.0)))))

    if t.style == "glass":
        alpha = max(85, min(200, int(round(alpha * 0.78))))
        bar_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255,255,255,0.22), stop:0.18 rgba({br},{bg},{bb},{alpha}), stop:1 rgba({br},{bg},{bb},{min(255,alpha+25)}))"
        bar_border = "1.5px solid rgba(255, 255, 255, 0.48)"
    elif t.style == "skeuo":
        bar_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(78,84,98,{alpha}), stop:0.5 rgba(52,56,66,{alpha}), stop:1 rgba(34,38,46,{alpha}))"
        bar_border = "1.5px solid rgba(255, 255, 255, 0.28)"
    elif t.style == "cyberpunk":
        bar_bg = f"rgba({br}, {bg}, {bb}, {alpha})"
        bar_border = f"1.5px solid {t.accent}"
    elif t.style == "steampunk":
        bar_bg = f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(62,43,28,{alpha}), stop:1 rgba(28,19,13,{alpha}))"
        bar_border = "1.5px solid #D99B43"
    else:
        bar_bg = f"rgba({br}, {bg}, {bb}, {alpha})"
        bar_border = f"1px solid {t.border}"

    return f"""
QFrame#FloatingBar {{
    background: {bar_bg};
    border: {bar_border};
    border-radius: {t.radius}px;
}}
QPushButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: {t.btn_radius}px;
    color: {t.text};
    padding: 0px;
}}
QPushButton:hover {{
    background-color: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.18);
}}
QPushButton:pressed {{
    background-color: rgba(255, 255, 255, 0.22);
}}
QPushButton:checked {{
    background-color: rgba({ar}, {ag}, {ab}, 0.40);
    border: 1.5px solid {t.accent};
}}
QPushButton#PrimaryAction {{
    background-color: {t.accent};
    border: 1px solid rgba({ar}, {ag}, {ab}, 0.75);
    color: #FFFFFF;
    font-family: "{t.font_family}";
    font-size: 12px;
    font-weight: 700;
    padding: 0px 10px;
}}
QPushButton#PrimaryAction:hover {{
    background-color: {t.accent_hover};
}}
QPushButton#CloseAction:hover {{
    background-color: rgba(239, 68, 68, 0.28);
    border: 1px solid rgba(248, 113, 113, 0.55);
}}
QFrame#BarSep {{
    background-color: {t.border};
    border: none;
}}
"""
