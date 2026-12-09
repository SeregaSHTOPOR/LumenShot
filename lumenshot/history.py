"""Screenshot history storage and modern dark gallery dialog."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME
from .config import get_config_dir
from .icons import create_app_icon, make_tool_icon
from .theme import ThemeTokens, build_dialog_qss, get_theme_tokens

MAX_HISTORY_ITEMS = 30

HISTORY_QSS = """
QDialog {
    background-color: #0F131E;
    color: #E2E8F0;
    font-family: "Segoe UI";
    font-size: 13px;
}
QLabel#Title {
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
}
QLabel#Muted {
    color: #94A3B8;
    font-size: 12px;
}
QScrollArea {
    background-color: transparent;
    border: none;
}
QWidget#GridContainer {
    background-color: transparent;
}
QFrame#HistoryCard {
    background-color: #151B2B;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 12px;
}
QFrame#HistoryCard:hover {
    border: 1px solid rgba(129, 140, 248, 0.55);
}
QLabel#ThumbBox {
    background-color: #0B0F19;
    border-radius: 8px;
}
QPushButton {
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 7px;
    color: #E2E8F0;
    padding: 5px 10px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.15);
}
QPushButton#Danger:hover {
    background-color: rgba(239, 68, 68, 0.25);
    border: 1px solid rgba(248, 113, 113, 0.55);
    color: #FCA5A5;
}
QPushButton#Primary {
    background-color: #6366F1;
    border: 1px solid rgba(165, 180, 252, 0.4);
    color: #FFFFFF;
}
QPushButton#Primary:hover {
    background-color: #4F46E5;
}
"""


@dataclass
class HistoryItem:
    id: str
    filename: str
    created_at: str
    width: int
    height: int


class HistoryManager:
    """Persists the latest 30 screenshots in %APPDATA%\\LumenShot\\history."""

    def __init__(self) -> None:
        self._dir = get_config_dir() / "history"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._meta_path = self._dir / "history.json"

    def _load_meta(self) -> List[HistoryItem]:
        if not self._meta_path.exists():
            return []
        try:
            raw = json.loads(self._meta_path.read_text(encoding="utf-8"))
            items = [HistoryItem(**entry) for entry in raw]
            return [it for it in items if (self._dir / it.filename).exists()]
        except Exception:
            return []

    def _save_meta(self, items: List[HistoryItem]) -> None:
        self._meta_path.write_text(
            json.dumps([asdict(it) for it in items], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add(self, image: QImage) -> Optional[HistoryItem]:
        if image.isNull():
            return None
        items = self._load_meta()
        uid = uuid.uuid4().hex[:12]
        fname = f"shot_{uid}.png"
        fpath = self._dir / fname
        if not image.save(str(fpath), "PNG"):
            return None

        item = HistoryItem(
            id=uid,
            filename=fname,
            created_at=datetime.now().strftime("%d.%m.%Y %H:%M"),
            width=image.width(),
            height=image.height(),
        )
        items.insert(0, item)

        # Trim old items beyond MAX_HISTORY_ITEMS
        for old in items[MAX_HISTORY_ITEMS:]:
            try:
                (self._dir / old.filename).unlink(missing_ok=True)
            except OSError:
                pass
        items = items[:MAX_HISTORY_ITEMS]
        self._save_meta(items)
        return item

    def list_items(self) -> List[HistoryItem]:
        return self._load_meta()

    def load_image(self, item: HistoryItem) -> QImage:
        fpath = self._dir / item.filename
        if not fpath.exists():
            return QImage()
        return QImage(str(fpath))

    def delete(self, item_id: str) -> None:
        items = self._load_meta()
        kept: List[HistoryItem] = []
        for it in items:
            if it.id == item_id:
                try:
                    (self._dir / it.filename).unlink(missing_ok=True)
                except OSError:
                    pass
            else:
                kept.append(it)
        self._save_meta(kept)

    def clear_all(self) -> None:
        for it in self._load_meta():
            try:
                (self._dir / it.filename).unlink(missing_ok=True)
            except OSError:
                pass
        self._save_meta([])


class HistoryDialog(QDialog):
    """Modern dark gallery window for browsing and reusing recent screenshots."""

    copy_requested = Signal(QImage)
    pin_requested = Signal(QImage)
    ocr_requested = Signal(QImage)
    edit_requested = Signal(QImage)
    save_requested = Signal(QImage)

    def __init__(
        self,
        manager: HistoryManager,
        tokens: Optional[ThemeTokens] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._manager = manager
        self.setWindowTitle(f"История скриншотов — {APP_NAME}")
        self.setWindowIcon(create_app_icon())
        self.resize(840, 580)
        self.setStyleSheet(build_dialog_qss(tokens or get_theme_tokens()))

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Header
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("История скриншотов", self)
        title.setObjectName("Title")
        self._count_lbl = QLabel("", self)
        self._count_lbl.setObjectName("Muted")
        title_col.addWidget(title)
        title_col.addWidget(self._count_lbl)
        header.addLayout(title_col)
        header.addStretch()

        clear_btn = QPushButton("Очистить историю", self)
        clear_btn.setObjectName("Danger")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_all)
        header.addWidget(clear_btn)
        root.addLayout(header)

        # Scrollable grid
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._grid_container = QWidget(self._scroll)
        self._grid_container.setObjectName("GridContainer")
        self._grid = QGridLayout(self._grid_container)
        self._grid.setContentsMargins(2, 2, 10, 2)
        self._grid.setSpacing(14)
        self._scroll.setWidget(self._grid_container)
        root.addWidget(self._scroll, 1)

        self.refresh()

    def refresh(self) -> None:
        while self._grid.count():
            child = self._grid.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        items = self._manager.list_items()
        self._count_lbl.setText(f"Сохранено последних снимков: {len(items)} из {MAX_HISTORY_ITEMS}")

        if not items:
            empty = QLabel("История пока пуста. Сделайте первый скриншот!", self._grid_container)
            empty.setObjectName("Muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(240)
            self._grid.addWidget(empty, 0, 0, 1, 3)
            return

        cols = 3
        for idx, item in enumerate(items):
            card = self._build_card(item)
            self._grid.addWidget(card, idx // cols, idx % cols)

        self._grid.setRowStretch((len(items) // cols) + 1, 1)

    def _build_card(self, item: HistoryItem) -> QFrame:
        card = QFrame(self._grid_container)
        card.setObjectName("HistoryCard")
        card.setFixedWidth(248)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        thumb = QLabel(card)
        thumb.setObjectName("ThumbBox")
        thumb.setFixedSize(228, 136)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)

        img = self._manager.load_image(item)
        if not img.isNull():
            pm = QPixmap.fromImage(img).scaled(
                220,
                128,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            thumb.setPixmap(pm)
        lay.addWidget(thumb)

        meta = QLabel(f"{item.created_at}  •  {item.width}×{item.height}", card)
        meta.setObjectName("Muted")
        lay.addWidget(meta)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(5)

        copy_btn = QPushButton("Копировать", card)
        copy_btn.setObjectName("Primary")
        copy_btn.setFixedHeight(30)
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(lambda checked=False, it=item: self._emit_action("copy", it))
        btn_row.addWidget(copy_btn, 1)

        edit_btn = QPushButton(card)
        edit_btn.setFixedSize(30, 30)
        edit_btn.setToolTip("Открыть в редакторе")
        edit_btn.setIcon(make_tool_icon("edit", "#A5B4FC"))
        edit_btn.setIconSize(QSize(16, 16))
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(lambda checked=False, it=item: self._emit_action("edit", it))
        btn_row.addWidget(edit_btn)

        pin_btn = QPushButton(card)
        pin_btn.setFixedSize(30, 30)
        pin_btn.setToolTip("Закрепить на экране (Pin)")
        pin_btn.setIcon(make_tool_icon("pin"))
        pin_btn.setIconSize(QSize(16, 16))
        pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pin_btn.clicked.connect(lambda checked=False, it=item: self._emit_action("pin", it))
        btn_row.addWidget(pin_btn)

        ocr_btn = QPushButton(card)
        ocr_btn.setFixedSize(30, 30)
        ocr_btn.setToolTip("Распознать текст (OCR)")
        ocr_btn.setIcon(make_tool_icon("ocr"))
        ocr_btn.setIconSize(QSize(16, 16))
        ocr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ocr_btn.clicked.connect(lambda checked=False, it=item: self._emit_action("ocr", it))
        btn_row.addWidget(ocr_btn)

        save_btn = QPushButton(card)
        save_btn.setFixedSize(30, 30)
        save_btn.setToolTip("Сохранить как...")
        save_btn.setIcon(make_tool_icon("save"))
        save_btn.setIconSize(QSize(16, 16))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(lambda checked=False, it=item: self._emit_action("save", it))
        btn_row.addWidget(save_btn)

        del_btn = QPushButton(card)
        del_btn.setObjectName("Danger")
        del_btn.setFixedSize(30, 30)
        del_btn.setToolTip("Удалить из истории")
        del_btn.setIcon(make_tool_icon("close", "#F87171"))
        del_btn.setIconSize(QSize(15, 15))
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(lambda checked=False, iid=item.id: self._delete_item(iid))
        btn_row.addWidget(del_btn)

        lay.addLayout(btn_row)
        return card

    def _emit_action(self, action: str, item: HistoryItem) -> None:
        img = self._manager.load_image(item)
        if img.isNull():
            return
        if action == "copy":
            self.copy_requested.emit(img)
        elif action == "pin":
            self.pin_requested.emit(img)
        elif action == "ocr":
            self.ocr_requested.emit(img)
        elif action == "edit":
            self.edit_requested.emit(img)
        elif action == "save":
            self.save_requested.emit(img)

    def _delete_item(self, item_id: str) -> None:
        self._manager.delete(item_id)
        self.refresh()

    def _clear_all(self) -> None:
        self._manager.clear_all()
        self.refresh()
