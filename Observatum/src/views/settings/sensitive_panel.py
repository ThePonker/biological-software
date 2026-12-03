"""Settings > Sensitive species (2 Dec 2026).

Wil's list of species that are never sent to iRecord (collectors: Violet Click Beetle, rare
longhorns), whichever job they are in and whether or not its embargo is released. The list lives in
observatum.db (shared/sensitive_species.py; scripts/upgrade_db_20261203.py makes the table).
Removing a species only sets removed_at: nothing is deleted. Every edit takes the app's usual
backup of observatum.db first. The ask_* / confirm methods are the only places a dialog opens.
"""
from __future__ import annotations

import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from shared import sensitive_species as ss
from shared.db_open import connect_ro, connect_rw
from shared.text_sizes import font_css

from ...themes import theme
from ..components.species_search import SpeciesSearch

NOT_SET_UP = "Not set up yet: run scripts\\upgrade_db_20261203.py (dry run first)."
EXPLAIN = ("Records of these species are never sent to iRecord, whichever job they are in and "
           "whether or not its embargo is released.")
HEADERS = ["Species", "TVK", "Note", "Added"]


class AddSpeciesDialog(QDialog):
    """Pick a species from the UKSI search (the same box Add Specimen uses) and add a note."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add sensitive species")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Species (search by scientific or common name):"))
        self.search = SpeciesSearch()
        lay.addWidget(self.search)
        lay.addWidget(QLabel("Note (optional):"))
        self.note = QLineEdit()
        self.note.setStyleSheet(theme().input_style())
        lay.addWidget(self.note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add")
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setStyleSheet(theme().button_primary_style())
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setStyleSheet(theme().button_cancel_style())
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)

    def chosen(self):
        """(scientific name, TVK, note) of the pick, or None when no species was picked from UKSI."""
        if not self.search.has_valid_selection():
            return None
        sp = self.search.get_selected_species()
        return (sp.get("scientific_name") or self.search.get_selected_name(), sp.get("tvk"),
                self.note.text().strip() or None)


class _Item(QTableWidgetItem):
    def __lt__(self, other):          # headings sort ignoring case
        return str(self.text()).lower() < str(other.text()).lower()


class SensitivePanel(QWidget):
    """The Sensitive species page. db_path: observatum.db (the settings tab's main database)."""

    def __init__(self, db_path=None, parent=None):
        super().__init__(parent)
        self._db_path = str(db_path) if db_path else None
        self._ready = False
        self._setup_ui()
        self.load_settings()

    def _button(self, text, slot, style):
        b = QPushButton(text)
        b.setStyleSheet(style)
        b.clicked.connect(lambda _c=False: slot())
        return b

    def _setup_ui(self):
        t = theme()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 20, 20)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setStyleSheet(f"color: {t.get('text_secondary')}; font-size: {font_css('body')};")
        outer.addWidget(self.message)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        intro = QLabel(EXPLAIN)
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {t.get('text_secondary')}; font-size: {font_css('caption')};")
        body.addWidget(intro)
        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)
        head = self.table.horizontalHeader()
        head.setStretchLastSection(False)
        head.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, len(HEADERS)):
            head.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setStyleSheet(t.table_style())
        body.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.add_btn = self._button("Add species…", self.add_species, t.button_primary_style())
        self.remove_btn = self._button("Remove from list", self.remove_selected, t.button_delete_style())
        row.addWidget(self.add_btn)
        row.addWidget(self.remove_btn)
        row.addStretch()
        body.addLayout(row)
        outer.addWidget(self.body, 1)

    # ---- loading -------------------------------------------------------------------------------
    def load_settings(self, message=""):
        """Read the list again and redraw. Missing table: the one-line 'not set up' message."""
        entries = []
        self._ready = False
        try:
            conn = connect_ro(self._db_path) if self._db_path else None
        except (sqlite3.Error, OSError):
            conn = None
        if conn is not None:
            try:
                if ss.tables_ready(conn):
                    self._ready = True
                    entries = ss.active(conn)
            except sqlite3.Error:
                self._ready = False
            finally:
                conn.close()
        self.body.setVisible(self._ready)
        self.message.setVisible(not self._ready or bool(message))
        self.message.setText(message if self._ready else NOT_SET_UP)
        tbl = self.table
        tbl.setSortingEnabled(False)
        tbl.setRowCount(len(entries))
        for i, e in enumerate(entries):
            vals = (e["species_name"], e["species_tvk"] or "", e["note"] or "", str(e["added_at"] or "")[:10])
            for c, v in enumerate(vals):
                it = _Item(v)
                if c == 0:
                    it.setData(Qt.ItemDataRole.UserRole, e["id"])
                tbl.setItem(i, c, it)
        tbl.setSortingEnabled(True)

    def refresh(self):
        self.load_settings()

    def selected_id(self):
        rows = self.table.selectionModel().selectedRows()
        return self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None

    # ---- asking (tests replace these) ----------------------------------------------------------
    def ask_species(self):
        """(name, tvk, note) from the add dialog, or None."""
        dlg = AddSpeciesDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        pick = dlg.chosen()
        if pick is None:
            QMessageBox.information(self, "Sensitive species", "Pick a species from the list that opens as you type.")
        return pick

    def confirm(self, text) -> bool:
        return QMessageBox.question(self, "Sensitive species", text) == QMessageBox.StandardButton.Yes

    def backup(self, label) -> bool:
        """The app's usual kept backup of observatum.db before an edit."""
        try:
            from shared.backup_service import backup_file_written
            return bool(backup_file_written(self._db_path, label))
        except Exception as e:  # noqa: BLE001 -- no backup, no edit
            print(f"[sensitive] backup unavailable: {e}")
            return False

    # ---- edits ---------------------------------------------------------------------------------
    def _run(self, label, action, *args):
        if not self.backup(label):
            self.load_settings("Not changed: the backup failed.")
            return None
        try:
            conn = connect_rw(self._db_path)
        except Exception as e:                 # away mode, or no database
            self.load_settings(str(e))
            return None
        text, result = "Done.", None
        try:
            result = action(conn, *args)
        except (ss.SensitiveError, sqlite3.Error) as e:
            text = f"Not changed: {e}"
        finally:
            conn.close()
        self.load_settings(text)
        return result

    def add_species(self):
        pick = self.ask_species()
        if pick is None:
            return None
        name, tvk, note = pick
        return self._run("pre-sensitive-add", ss.add, name, tvk, note)

    def remove_selected(self):
        eid = self.selected_id()
        if eid is None:
            return None
        name = self.table.item(self.table.selectionModel().selectedRows()[0].row(), 0).text()
        if not self.confirm(f"Take {name} off the sensitive species list? Its records will be "
                            "able to go to iRecord again."):
            return None
        return self._run("pre-sensitive-remove", ss.remove, eid)
