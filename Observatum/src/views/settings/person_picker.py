"""person_picker -- choose one person from the People list (Settings > People: Merge into, Move
spelling to, Attach to). Wil, 2 Dec 2026: the drop-down box showed no arrow and looked like an
empty text field. This is a plain list with a search field; the closest person is already
selected, or nothing is when no name is close, and OK stays greyed until a person is chosen.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout)

from ...themes import theme


class PersonPicker(QDialog):
    """names: [(person id, standard name, spellings count)] in the order to show; start: the id to
    select first, or None."""

    def __init__(self, parent, title: str, label: str, names, start=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(380, 440)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(label))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type to find a name...")
        self.search.setStyleSheet(theme().input_style())
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.list = QListWidget()
        for pid, name, n in names:
            it = QListWidgetItem(f"{name}    ({n} spelling{'s' if n != 1 else ''})")
            it.setData(Qt.ItemDataRole.UserRole, pid)
            it.setData(Qt.ItemDataRole.UserRole + 1, name.lower())
            self.list.addItem(it)
            if pid == start:
                self.list.setCurrentItem(it)
        self.list.itemSelectionChanged.connect(self._update_ok)
        self.list.itemDoubleClicked.connect(lambda _it: self.accept())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addStretch()
        self.ok = QPushButton("OK")
        self.ok.setStyleSheet(theme().button_primary_style())
        self.ok.clicked.connect(self.accept)
        cancel = QPushButton("Cancel")
        cancel.setStyleSheet(theme().button_secondary_style())
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        lay.addLayout(row)
        self._update_ok()
        if self.list.currentItem() is not None:
            self.list.scrollToItem(self.list.currentItem(), QListWidget.ScrollHint.PositionAtCenter)
        self.search.setFocus()

    def _filter(self, text: str):
        t = text.strip().lower()
        for i in range(self.list.count()):
            it = self.list.item(i)
            it.setHidden(bool(t) and t not in it.data(Qt.ItemDataRole.UserRole + 1))
        cur = self.list.currentItem()
        if cur is None or cur.isHidden():
            shown = [self.list.item(i) for i in range(self.list.count()) if not self.list.item(i).isHidden()]
            self.list.setCurrentItem(shown[0] if len(shown) == 1 else None)
        self._update_ok()

    def _update_ok(self):
        cur = self.list.currentItem()
        self.ok.setEnabled(cur is not None and not cur.isHidden())

    def chosen(self):
        cur = self.list.currentItem()
        return cur.data(Qt.ItemDataRole.UserRole) if cur is not None and not cur.isHidden() else None
