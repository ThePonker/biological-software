"""Settings > People (People list, stage 1, 2 Dec 2026).

Shows the People list (shared/people.py): each person's standard name, their spellings and how many
times each is used, and the names in the data that are not matched yet. Renaming, moving a spelling,
merging, attaching a name and adding a person change only the two People tables, never a record.
Every edit asks first; the ask_* methods are the only places that open a dialog.
"""
from __future__ import annotations

import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from shared import people as pp
from shared.db_open import connect_ro, connect_rw
from shared.text_sizes import font_css

from ...themes import theme

def closest_name(near: str, names: list) -> str | None:
    """The name most like `near` with the same first initial, when it is alike enough (surnames
    at least 75% the same by difflib); else None."""
    from difflib import SequenceMatcher

    def parts(n):
        sur, _, rest = n.partition(",")
        return sur.strip().lower(), rest.strip()[:1].upper()
    sur, ini = parts(near)
    scored = [(SequenceMatcher(None, sur, parts(n)[0]).ratio(), n) for n in names
              if (parts(n)[1] == ini or not ini) and n != near]      # no initial ("Legg"): surname only
    score, best = max(scored, default=(0.0, None))
    return best if score >= 0.75 else None


def _as_standard(text) -> str:
    """'Wil Heeey' -> 'Heeey, W.' to find the closest person; '' when it cannot be read."""
    try:
        return pp.build_standard(str(text or "")) or ""
    except Exception:  # noqa: BLE001 -- only a starting point for the box
        return ""


NOT_SET_UP = "The People list is not set up yet: run scripts\\add_people_tables.py (dry run first)."


def _table(headers, selectable=True):
    tbl = QTableWidget(0, len(headers))
    tbl.setHorizontalHeaderLabels(headers)
    tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tbl.verticalHeader().setVisible(False)
    tbl.setSortingEnabled(True)
    head = tbl.horizontalHeader()          # the name takes the spare width; counts fit their numbers
    head.setStretchLastSection(False)
    head.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for col in range(1, len(headers)):
        head.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
    tbl.setStyleSheet(theme().table_style())
    return tbl


_SORT = Qt.ItemDataRole.UserRole + 1


class _SortItem(QTableWidgetItem):
    """Sorts by its own key: numbers as numbers ("51,696" after "3,183"), names ignoring case."""
    def __lt__(self, other):
        a, b = self.data(_SORT), other.data(_SORT)
        if a is None or b is None or type(a) is not type(b):
            return super().__lt__(other)
        return a < b


def _item(text, align_right=False, data=None, sort=None):
    it = _SortItem(str(text))
    if align_right:
        it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if data is not None:
        it.setData(Qt.ItemDataRole.UserRole, data)
    it.setData(_SORT, sort if sort is not None else str(text).lower())
    return it


def _filling(tbl, fill):
    """Fill a table with sorting off (rows would jump about while being added), then sort it again
    by the column the user last clicked (Wil, 2 Dec: click a heading to sort)."""
    tbl.setSortingEnabled(False)
    fill()
    tbl.setSortingEnabled(True)


class PeoplePanel(QWidget):
    """The People page. db_path: observatum.db (the settings tab's main database)."""

    def __init__(self, db_path=None, parent=None):
        super().__init__(parent)
        self._db_path = str(db_path) if db_path else None
        self._people = pp.People()
        self._uses = {}            # spelling_key -> uses
        self._parts = {}           # part -> uses
        self._ready = False
        self._setup_ui()
        self.load_settings()

    # ---- layout --------------------------------------------------------------------------------
    def _button(self, text, slot, primary=False):
        b = QPushButton(text)
        b.setStyleSheet(theme().button_primary_style() if primary else theme().button_secondary_style())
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
        intro = QLabel("One standard name for each person, for display, filtering and suggestions. "
                       "The records themselves are never changed: iRecord's spellings stay as iRecord wrote them.")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {t.get('text_secondary')}; font-size: {font_css('caption')};")
        body.addWidget(intro)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search people and spellings...")
        self.search.setStyleSheet(t.input_style())
        self.search.textChanged.connect(lambda _t: self._fill_people())
        body.addWidget(self.search)

        top = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("People"))
        self.people_table = _table(["Standard name", "Spellings", "Uses"])
        self.people_table.sortByColumn(2, Qt.SortOrder.DescendingOrder)   # most used first
        self.people_table.itemSelectionChanged.connect(self._fill_spellings)
        left.addWidget(self.people_table)
        top.addLayout(left, 1)
        right = QVBoxLayout()
        self.spellings_label = QLabel("Spellings")
        right.addWidget(self.spellings_label)
        self.spellings_table = _table(["Spelling", "Uses"])
        self.spellings_table.sortByColumn(1, Qt.SortOrder.DescendingOrder)   # most used first
        right.addWidget(self.spellings_table)
        buttons = QHBoxLayout()
        self.rename_btn = self._button("Rename…", self.rename_selected)
        self.move_btn = self._button("Move spelling to…", self.move_selected)
        self.merge_btn = self._button("Merge into…", self.merge_selected)
        for b in (self.rename_btn, self.move_btn, self.merge_btn):
            buttons.addWidget(b)
        buttons.addStretch()
        right.addLayout(buttons)
        top.addLayout(right, 1)
        body.addLayout(top, 3)

        body.addWidget(QLabel("Not matched yet"))
        self.unmatched_table = _table(["Name in the data", "Uses"])
        self.unmatched_table.sortByColumn(1, Qt.SortOrder.DescendingOrder)   # most used first
        body.addWidget(self.unmatched_table, 2)
        row = QHBoxLayout()
        self.attach_btn = self._button("Attach to…", self.attach_selected)
        self.new_btn = self._button("New person…", self.new_from_selected, primary=True)
        row.addWidget(self.attach_btn)
        row.addWidget(self.new_btn)
        row.addStretch()
        body.addLayout(row)
        outer.addWidget(self.body, 1)

    # ---- loading -------------------------------------------------------------------------------
    def load_settings(self):
        """Read the list and the names in the data again, and redraw."""
        self._ready = False
        self._people, self._uses, self._parts = pp.People(), {}, {}
        try:
            conn = connect_ro(self._db_path) if self._db_path else None
        except (sqlite3.Error, OSError):
            conn = None
        if conn is not None:
            try:
                if pp.tables_ready(conn):
                    self._ready = True
                    self._people = pp.People.load(conn)
                    # a pair such as "Wil Heeney, John Lamin" counts once for each of the two, and
                    # spellings that read the same ("Heeney, Wil" / "Heeney, Wil.") add up (2 Dec)
                    known = self._people.by_key
                    self._parts = pp.resolve_pairs(pp.part_counts(conn), lambda x: pp.spelling_key(x) in known)
                    self._uses = {}
                    for part, n in self._parts.items():
                        key = pp.spelling_key(part)
                        self._uses[key] = self._uses.get(key, 0) + n
            except sqlite3.Error:
                self._ready = False
            finally:
                conn.close()
        self.body.setVisible(self._ready)
        self.message.setVisible(not self._ready)
        self.message.setText("" if self._ready else NOT_SET_UP)
        if self._ready:
            self._fill_people()
            self._fill_unmatched()

    def refresh(self):
        self.load_settings()

    def _person_uses(self, pid):
        return sum(self._uses.get(pp.spelling_key(s), 0) for s in self._people.spellings.get(pid, []))

    def _fill_people(self):
        s = self.search.text().strip().lower()
        keep = self.selected_person_id()
        rows = []
        for pid, name in self._people.names.items():
            sps = self._people.spellings.get(pid, [])
            if not sps:
                continue                       # merged away: no spellings left
            if s and s not in name.lower() and not any(s in x.lower() for x in sps):
                continue
            rows.append((name, len(sps), self._person_uses(pid), pid))
        rows.sort(key=lambda r: (-r[2], r[0]))
        tbl = self.people_table
        tbl.blockSignals(True)

        def fill():
            tbl.setRowCount(len(rows))
            for i, (name, n, uses, pid) in enumerate(rows):
                tbl.setItem(i, 0, _item(name, data=pid))
                tbl.setItem(i, 1, _item(n, True, sort=n))
                tbl.setItem(i, 2, _item(f"{uses:,}", True, sort=uses))
        _filling(tbl, fill)
        for i in range(tbl.rowCount()):
            if tbl.item(i, 0).data(Qt.ItemDataRole.UserRole) == keep:
                tbl.selectRow(i)
        tbl.blockSignals(False)
        tbl.resizeColumnToContents(1)
        self._fill_spellings()

    def _fill_spellings(self):
        pid = self.selected_person_id()
        sps = sorted(self._people.spellings.get(pid, []),
                     key=lambda x: (-self._uses.get(pp.spelling_key(x), 0), x))
        self.spellings_label.setText(f"Spellings of {self._people.names[pid]}" if pid in self._people.names
                                     else "Spellings")
        tbl = self.spellings_table

        def fill():
            tbl.setRowCount(len(sps))
            for i, sp in enumerate(sps):
                n = self._uses.get(pp.spelling_key(sp), 0)
                tbl.setItem(i, 0, _item(sp, data=pp.spelling_key(sp)))
                tbl.setItem(i, 1, _item(f"{n:,}", True, sort=n))
        _filling(tbl, fill)

    def _fill_unmatched(self):
        rows = pp.unmatched(None, self._people, self._parts)
        tbl = self.unmatched_table

        def fill():
            tbl.setRowCount(len(rows))
            for i, (part, n) in enumerate(rows):
                tbl.setItem(i, 0, _item(part, data=part))
                tbl.setItem(i, 1, _item(f"{n:,}", True, sort=n))
        _filling(tbl, fill)

    # ---- selection -----------------------------------------------------------------------------
    @staticmethod
    def _selected(tbl):
        rows = tbl.selectionModel().selectedRows()
        return tbl.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None

    def selected_person_id(self):
        return self._selected(self.people_table)

    def selected_spelling_key(self):
        return self._selected(self.spellings_table)

    def selected_unmatched(self):
        return self._selected(self.unmatched_table)

    # ---- asking (the only places a dialog opens; tests replace them) ---------------------------
    def ask_text(self, title, label, default=""):
        text, ok = QInputDialog.getText(self, title, label, text=default)
        return text if ok else None

    def ask_person(self, title, label, exclude=None, near=None):
        """The id of a person chosen in the picker (person_picker.py), or None. The person whose
        name is closest to `near` is selected to start with (same first initial, most alike
        surname: "Heeey, W." -> "Heeney, W.J."; "Legg" -> "Legg, G."); otherwise nobody is, and
        OK stays greyed -- never the first name in the list (Wil, 2 Dec: Merge offered Alder, R.)."""
        names = [(pid, n, len(self._people.spellings.get(pid, ())))
                 for pid, n in sorted(self._people.names.items(), key=lambda kv: kv[1].lower())
                 if pid != exclude and self._people.spellings.get(pid)]
        best = closest_name(near, [n for _p, n, _c in names]) if near else None
        start = next((pid for pid, n, _c in names if n == best), None)
        return self.pick_person(title, label, names, start)

    def pick_person(self, title, label, names, start):
        """Show the picker; returns the chosen id or None (replaced in tests)."""
        from .person_picker import PersonPicker
        dlg = PersonPicker(self, title, label, names, start)
        return dlg.chosen() if dlg.exec() == PersonPicker.DialogCode.Accepted else None

    def confirm(self, text) -> bool:
        return QMessageBox.question(self, "People", text) == QMessageBox.StandardButton.Yes

    # ---- edits ---------------------------------------------------------------------------------
    def backup(self, label) -> bool:
        """The app's usual kept backup of observatum.db before an edit (as sensitive_panel)."""
        try:
            from shared.backup_service import backup_file_written
            return bool(backup_file_written(self._db_path, label))
        except Exception as e:  # noqa: BLE001 -- no backup, no edit
            print(f"[people] backup unavailable: {e}")
            return False

    def _run(self, label, action, *args):
        """Back up, then run one People edit on its own connection; show what happened (or why
        not). A failed backup refuses the edit."""
        if not self.backup(label):
            self.message.setVisible(True)
            self.message.setText("Not changed: the backup failed.")
            return None
        try:
            conn = connect_rw(self._db_path)
        except Exception as e:                 # away mode, or no database
            self.message.setVisible(True)
            self.message.setText(str(e))
            return None
        try:
            result = action(conn, *args)
            text = result if isinstance(result, str) else "Done."
        except (pp.PeopleError, sqlite3.Error) as e:
            result, text = None, f"Not changed: {e}"
        finally:
            conn.close()
        self.load_settings()
        self.message.setVisible(True)
        self.message.setText(text)
        return result

    def rename_selected(self):
        pid = self.selected_person_id()
        if pid is None:
            return None
        new = self.ask_text("Rename", "Standard name:", self._people.names[pid])
        if new and new.strip() != self._people.names[pid] and self.confirm(
                f"Rename {self._people.names[pid]} to {new.strip()}? No record is changed."):
            return self._run("pre-people-rename", pp.rename, pid, new)
        return None

    def move_selected(self):
        pid, key = self.selected_person_id(), self.selected_spelling_key()
        if pid is None or key is None:
            return None
        spelling = next((sp for sp in self._people.spellings.get(pid, []) if pp.spelling_key(sp) == key), "")
        dest = self.ask_person("Move spelling", "Move it to:", exclude=pid, near=_as_standard(spelling))
        if dest is not None and self.confirm(f"Move this spelling to {self._people.names[dest]}?"):
            return self._run("pre-people-move-spelling", pp.move_spelling, key, dest)
        return None

    def merge_selected(self):
        pid = self.selected_person_id()
        if pid is None:
            return None
        dest = self.ask_person("Merge", "Merge into:", exclude=pid, near=self._people.names[pid])
        if dest is not None and self.confirm(
                f"Merge {self._people.names[pid]} into {self._people.names[dest]}? All its spellings move."):
            return self._run("pre-people-merge", pp.merge, pid, dest)
        return None

    def attach_selected(self):
        part = self.selected_unmatched()
        if part is None:
            return None
        dest = self.ask_person("Attach", f"Attach {part} to:", near=_as_standard(part))
        if dest is not None and self.confirm(f"Attach {part} to {self._people.names[dest]}?"):
            return self._run("pre-people-attach", pp.attach, part, dest)
        return None

    def new_from_selected(self):
        part = self.selected_unmatched()
        if part is None:
            return None
        std = self.ask_text("New person", "Standard name:", pp.build_standard(part))
        if std and self.confirm(f"Add {std.strip()} as a new person with the spelling {part}?"):
            return self._run("pre-people-new-person", pp.new_person, std, [part])
        return None
