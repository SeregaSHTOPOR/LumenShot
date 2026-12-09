"""Global Windows hotkey manager using Win32 RegisterHotKey + ultra-light WH_KEYBOARD_LL fallback.

Guarantees PrintScreen (and any OS-claimed combo like Win+Shift+S) is cleanly intercepted
before Windows Snipping Tool, with 0% idle CPU usage.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Callable, Dict, Optional, Tuple

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

try:
    import winreg
except ImportError:  # pragma: no cover
    winreg = None

WM_HOTKEY = 0x0312
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WH_KEYBOARD_LL = 13

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LWIN = 0x5B
VK_RWIN = 0x5C

SPECIAL_VK_MAP: Dict[str, int] = {
    "PRINTSCREEN": 0x2C,
    "PRTSC": 0x2C,
    "SNAPSHOT": 0x2C,
    "PRINT": 0x2C,
    "PAUSE": 0x13,
    "SCROLLLOCK": 0x91,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "BACKSPACE": 0x08,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "OEM_3": 0xC0,
    "`": 0xC0,
    "~": 0xC0,
    "-": 0xBD,
    "=": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
    "\\": 0xDC,
}

for _i in range(1, 25):
    SPECIAL_VK_MAP[f"F{_i}"] = 0x6F + _i
for _c in range(ord("0"), ord("9") + 1):
    SPECIAL_VK_MAP[chr(_c)] = _c
for _c in range(ord("A"), ord("Z") + 1):
    SPECIAL_VK_MAP[chr(_c)] = _c

VK_TO_CANONICAL_NAME: Dict[int, str] = {
    0x2C: "PrintScreen",
    0x13: "Pause",
    0x91: "ScrollLock",
    0x2D: "Insert",
    0x2E: "Delete",
    0x24: "Home",
    0x23: "End",
    0x21: "PageUp",
    0x22: "PageDown",
    0x20: "Space",
    0x09: "Tab",
    0x0D: "Enter",
    0x08: "Backspace",
    0x26: "Up",
    0x28: "Down",
    0x25: "Left",
    0x27: "Right",
    0xC0: "`",
    0xBD: "-",
    0xBB: "=",
    0xDB: "[",
    0xDD: "]",
    0xBA: ";",
    0xDE: "'",
    0xBC: ",",
    0xBE: ".",
    0xBF: "/",
    0xDC: "\\",
}
for _i in range(1, 25):
    VK_TO_CANONICAL_NAME[0x6F + _i] = f"F{_i}"
for _c in range(ord("0"), ord("9") + 1):
    VK_TO_CANONICAL_NAME[_c] = chr(_c)
for _c in range(ord("A"), ord("Z") + 1):
    VK_TO_CANONICAL_NAME[_c] = chr(_c)

CANONICAL_MODIFIERS = {
    "CTRL": ("Ctrl", MOD_CONTROL),
    "CONTROL": ("Ctrl", MOD_CONTROL),
    "ALT": ("Alt", MOD_ALT),
    "SHIFT": ("Shift", MOD_SHIFT),
    "WIN": ("Win", MOD_WIN),
    "META": ("Win", MOD_WIN),
}


def disable_windows_snipping_printscreen() -> None:
    """Disable Windows 11 'Use Print Screen to open Snipping Tool' in HKCU."""
    if winreg is None:
        return
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Keyboard") as key:
            winreg.SetValueEx(key, "PrintScreenKeyForSnippingEnabled", 0, winreg.REG_DWORD, 0)
    except OSError:
        pass


def vk_to_key_name(vk: int) -> Optional[str]:
    return VK_TO_CANONICAL_NAME.get(int(vk))


def parse_hotkey(hotkey_str: str) -> Optional[Tuple[int, int]]:
    if not hotkey_str or not hotkey_str.strip():
        return None
    parts = [p.strip() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return None
    modifiers = 0
    vk: Optional[int] = None
    for part in parts:
        upper = part.upper()
        if upper in CANONICAL_MODIFIERS:
            modifiers |= CANONICAL_MODIFIERS[upper][1]
        elif upper in SPECIAL_VK_MAP:
            vk = SPECIAL_VK_MAP[upper]
        else:
            return None
    if vk is None:
        return None
    return modifiers, vk


def normalize_hotkey(hotkey_str: str) -> str:
    if not hotkey_str or not hotkey_str.strip():
        return ""
    parts = [p.strip() for p in hotkey_str.split("+") if p.strip()]
    mods_present = set()
    key_name = ""
    for part in parts:
        upper = part.upper()
        if upper in CANONICAL_MODIFIERS:
            mods_present.add(CANONICAL_MODIFIERS[upper][0])
        elif upper in ("PRINTSCREEN", "PRTSC", "SNAPSHOT", "PRINT"):
            key_name = "PrintScreen"
        elif upper in SPECIAL_VK_MAP:
            key_name = upper if len(upper) <= 3 else part
        else:
            return ""
    if not key_name:
        return ""
    ordered_mods = [m for m in ("Ctrl", "Alt", "Shift", "Win") if m in mods_present]
    return "+".join(ordered_mods + [key_name])


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


_HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[int], None]) -> None:
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, eventType, message):
        if eventType == b"windows_generic_MSG":
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    self._callback(int(msg.wParam))
                    return True, 0
            except Exception:
                pass
        return False, 0


class GlobalHotkeyManager(QObject):
    """Registers Win32 global hotkeys with automatic WH_KEYBOARD_LL override for PrintScreen / OS combos."""

    triggered = Signal(str)

    def __init__(self, app) -> None:
        super().__init__()
        self._app = app
        self._user32 = ctypes.windll.user32
        self._user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        self._user32.CallNextHookEx.restype = ctypes.c_ssize_t
        self._user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        self._user32.SetWindowsHookExW.restype = wintypes.HHOOK

        self._next_id = 1001
        self._id_to_action: Dict[int, str] = {}
        self._action_to_id: Dict[str, int] = {}
        self._action_status: Dict[str, Tuple[bool, str]] = {}

        # Low-level hook bindings: (modifiers, vk) -> action
        self._ll_bindings: Dict[Tuple[int, int], str] = {}
        self._action_to_ll: Dict[str, Tuple[int, int]] = {}
        self._ll_hook: Optional[wintypes.HHOOK] = None
        self._ll_proc = _HOOKPROC(self._ll_keyboard_callback)

        self._filter = _WinHotkeyFilter(self._on_hotkey)
        self._app.installNativeEventFilter(self._filter)

    def _on_hotkey(self, hotkey_id: int) -> None:
        action = self._id_to_action.get(hotkey_id)
        if action:
            self.triggered.emit(action)

    def _current_modifiers(self) -> int:
        mods = 0
        if self._user32.GetAsyncKeyState(VK_CONTROL) & 0x8000:
            mods |= MOD_CONTROL
        if self._user32.GetAsyncKeyState(VK_MENU) & 0x8000:
            mods |= MOD_ALT
        if self._user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
            mods |= MOD_SHIFT
        if (self._user32.GetAsyncKeyState(VK_LWIN) & 0x8000) or (
            self._user32.GetAsyncKeyState(VK_RWIN) & 0x8000
        ):
            mods |= MOD_WIN
        return mods

    def _ll_keyboard_callback(self, nCode: int, wParam: int, lParam: int) -> int:
        if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN) and self._ll_bindings:
            try:
                info = ctypes.cast(lParam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                vk = int(info.vkCode)
                # Quick exit if vk isn't in any hooked binding
                mods = self._current_modifiers()
                action = self._ll_bindings.get((mods, vk))
                if action is not None:
                    self.triggered.emit(action)
                    return 1  # Swallow key so Windows Snipping Tool never opens!
            except Exception:
                pass
        return int(self._user32.CallNextHookEx(self._ll_hook, nCode, wParam, lParam))

    def _sync_ll_hook(self) -> None:
        if self._ll_bindings and not self._ll_hook:
            self._ll_hook = self._user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._ll_proc, None, 0)
        elif not self._ll_bindings and self._ll_hook:
            try:
                self._user32.UnhookWindowsHookEx(self._ll_hook)
            except Exception:
                pass
            self._ll_hook = None

    def unregister_all(self) -> None:
        for hid in list(self._id_to_action.keys()):
            try:
                self._user32.UnregisterHotKey(None, hid)
            except Exception:
                pass
        self._id_to_action.clear()
        self._action_to_id.clear()
        self._ll_bindings.clear()
        self._action_to_ll.clear()
        self._sync_ll_hook()
        self._action_status.clear()

    def register(self, action: str, hotkey_str: str) -> Tuple[bool, str]:
        # Remove previous binding for this action
        old_id = self._action_to_id.pop(action, None)
        if old_id is not None:
            self._id_to_action.pop(old_id, None)
            try:
                self._user32.UnregisterHotKey(None, old_id)
            except Exception:
                pass
        old_ll = self._action_to_ll.pop(action, None)
        if old_ll is not None:
            self._ll_bindings.pop(old_ll, None)

        if not hotkey_str or not hotkey_str.strip():
            self._sync_ll_hook()
            status = (True, "Не назначено")
            self._action_status[action] = status
            return status

        parsed = parse_hotkey(hotkey_str)
        if parsed is None:
            self._sync_ll_hook()
            status = (False, "Некорректная комбинация")
            self._action_status[action] = status
            return status

        modifiers, vk = parsed

        # If PrintScreen is bound, proactively disable Windows Snipping Tool PrintScreen hijack
        # AND use the low-level hook so PrintScreen is ALWAYS intercepted cleanly!
        if vk == 0x2C:
            disable_windows_snipping_printscreen()
            self._ll_bindings[(modifiers, vk)] = action
            self._action_to_ll[action] = (modifiers, vk)
            self._sync_ll_hook()
            ok_hook = bool(self._ll_hook)
            status = (ok_hook, "Активно (перехват)" if ok_hook else "Ошибка перехвата")
            self._action_status[action] = status
            return status

        hid = self._next_id
        self._next_id += 1
        ok = bool(self._user32.RegisterHotKey(None, hid, modifiers | MOD_NOREPEAT, vk))
        if ok:
            self._id_to_action[hid] = action
            self._action_to_id[action] = hid
            status = (True, "Активно")
        else:
            # Fallback to WH_KEYBOARD_LL so even OS-reserved combos like Win+Shift+S work!
            self._ll_bindings[(modifiers, vk)] = action
            self._action_to_ll[action] = (modifiers, vk)
            self._sync_ll_hook()
            if self._ll_hook:
                status = (True, "Активно (перехват)")
            else:
                status = (False, "Занято системой")

        self._action_status[action] = status
        return status

    def get_status(self, action: str) -> Tuple[bool, str]:
        return self._action_status.get(action, (True, "Не назначено"))

    def shutdown(self) -> None:
        self.unregister_all()
        try:
            self._app.removeNativeEventFilter(self._filter)
        except Exception:
            pass
