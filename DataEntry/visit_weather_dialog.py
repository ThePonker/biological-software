"""Visits & weather (Round A, Nov 2026): one row per survey date and site of the open job, with
the weather typed as short text. Saved to visit_weather (shared/visit_weather.py), keyed by the
job's project + client + date + site, for the report tools. A day the job holds at one site only
is one row; several sites on one day give one row each (3 Dec 2026). Personal jobs keep their
weather on the phone (doc 92 section 4.2): nothing is saved for them."""
from __future__ import annotations

import sqlite3
from typing import Dict, List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from DataEntry import theme
from shared import visit_weather as vw
from shared.display_format import day_dmy
from shared.text_sizes import font_css

# (header, field) for every column after Date: the order is written once, here.
COLUMNS = [("Start time", "start_time"), ("End time", "end_time"),
           ("Temp start", "temperature"), ("Temp end", "temperature_end"),
           ("Wind start", "wind"), ("Wind end", "wind_end"),
           ("Cloud start", "cloud"), ("Cloud end", "cloud_end"), ("Notes", "notes")]
HEAD = ["Date", "Site"] + [h for h, _ in COLUMNS]
FIXED = 2                                    # Date and Site are not typed in
FIELD_OF = {c: f for c, (_, f) in enumerate(COLUMNS, start=FIXED)}
MISSING_MSG = ("Weather can't be saved yet: run py -3.14 scripts\\add_report_tables.py --apply "
               "(close the apps first).")
OLD_SHAPE_MSG = ("End-of-visit weather and times can't be saved yet: run "
                 "py -3.14 scripts\\add_report_tables.py --apply (close the apps first).")
AWAY_MSG = "Away machine (read-only copy): weather can't be saved here."
PERSONAL_MSG = ("Personal jobs: weather stays with the phone's own records and is not saved "
                "for reports.")
SITE_MSG = ("This job has more than one site on a day: run py -3.14 scripts\\upgrade_db_20261203.py "
            "--apply (close the apps first) to save weather for each site.")


def committed_visits(conn, project, client) -> List[tuple]:
    """[(iso date, site)] of the project's records already committed to Observatum (its own,
    Commercial), so a reopened job can still have weather typed for them (review 3 Dec 2026)."""
    try:
        return [(r[0], " ".join(str(r[1] or "").split())) for r in conn.execute(
            "SELECT DISTINCT date, site_name FROM observations WHERE record_type='Commercial' "
            "AND COALESCE(TRIM(project_name),'')=? AND COALESCE(TRIM(client),'')=? "
            "AND date IS NOT NULL AND date<>''", ((project or "").strip(), (client or "").strip()))
            if len(str(r[0])) == 10]
    except sqlite3.Error:
        return []


def job_visits(conn, job_id) -> List[tuple]:
    """[(iso date, site)] the job's rows hold, one per date and site ('' for no site)."""
    try:
        have = {r[1] for r in conn.execute("PRAGMA table_info(entry_staging)")}
        site = "site_name" if "site_name" in have else "''"
        return [(r[0], " ".join(str(r[1] or "").split())) for r in conn.execute(
            f"SELECT DISTINCT date, {site} FROM entry_staging WHERE job_id=? AND date IS NOT NULL "
            "AND date<>''", (job_id,))]
    except sqlite3.Error:
        return []


def job_project_client(job: Dict):
    """Project and client as commit writes them (no trimming): the keys the weather is saved
    under, the same as Examen's preview and the committed observations carry. The job's name
    stands in when it has no project, as in the preview."""
    return (job.get("project") or job.get("name") or ""), (job.get("client") or "")


def _dmy(iso: str) -> str:
    return day_dmy(iso)


class VisitWeatherDialog(QDialog):
    def __init__(self, conn, job: Dict, parent=None):
        super().__init__(parent)
        self._job = job
        self._db = vw.db_path_of(conn)    # read and saved in the one database
        self.project, self.client = job_project_client(job)
        self.setWindowTitle("Visits & weather")
        self.resize(1300, 480)
        self.setStyleSheet(theme.input_qss())
        v = QVBoxLayout(self)
        head = QLabel(f"<b>Project:</b> {self.project} &nbsp;&middot;&nbsp; "
                      f"<b>Client:</b> {self.client or '(none)'}")
        head.setWordWrap(True)
        head.setStyleSheet(f"color: {theme.INK}; font-size: {font_css('body')};")
        v.addWidget(head)

        staged = set(job_visits(conn, job["id"]))
        if (job.get("mode") or "") == "Commercial":   # a reopened job: its committed days too
            staged |= set(committed_visits(conn, self.project, self.client))
        saved = vw.weather_rows(self.project, self.client, db=self._db)
        self.site_ok = vw.site_ready(self._db)
        # a day held at one site only is one row; a saved row with no site joins it
        # sites compared ignoring case and spacing; the job's own spelling is shown
        by_day: Dict[str, Dict[str, str]] = {}
        for d, site in sorted(staged) + sorted(set(saved) - staged):
            by_day.setdefault(d, {}).setdefault(site.casefold(), site)
        self.visits: List[tuple] = []
        for d in sorted(by_day):
            real = sorted(v for k, v in by_day[d].items() if k)
            self.visits += [(d, site) for site in (real or [""])]
        self.dates: List[str] = [d for d, _ in self.visits]
        several = any(len([k for k in by_day[d] if k]) > 1 for d in by_day)
        # a day at one site is saved with no site (it stands for the day, and survives a site
        # being renamed later) unless a row is already held under that site's name (review 3 Dec)
        held = {(d, s_.casefold()) for d, s_ in saved}
        self._save_site = {
            (d, site): (site if (len([k for k in by_day[d] if k]) > 1
                                 or (d, site.casefold()) in held) else "")
            for d, site in self.visits}

        self.table = QTableWidget(len(self.visits), len(HEAD))
        self.table.setHorizontalHeaderLabels(HEAD)
        self.table.verticalHeader().setVisible(False)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h.setStretchLastSection(True)
        self.table.setColumnWidth(0, 110)
        self.table.setColumnWidth(1, 130)
        for c, f in FIELD_OF.items():
            self.table.setColumnWidth(c, 90 if vw.KIND_OF[f] == "time" else 110)
        self.new_ok = vw.new_columns_ready(self._db)
        for r, (iso, site) in enumerate(self.visits):
            for c, text in ((0, _dmy(iso)), (1, site)):
                it = QTableWidgetItem(text)
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, c, it)
            w = vw.for_visit(saved, iso, site)
            for c, f in FIELD_OF.items():
                it = QTableWidgetItem(w.get(f, ""))
                if f in vw.NEW_FIELDS and not self.new_ok:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, c, it)
                self._mark_time(it)
        self.table.setItemDelegate(_HintDelegate(self.table))
        self.table.itemChanged.connect(self._add_unit)
        v.addWidget(self.table, 1)

        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setStyleSheet(f"color: {theme.MUTED}; font-size: {font_css('small')};")
        v.addWidget(self.note)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.save_btn = QPushButton("Save")
        self.save_btn.setStyleSheet(theme.button_primary_qss())
        self.save_btn.clicked.connect(self._save)
        btns.addWidget(self.save_btn)
        cancel = QPushButton("Cancel")
        cancel.setStyleSheet(theme.button_secondary_qss())
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        v.addLayout(btns)

        from shared.away_mode import away_active
        if (job.get("mode") or "") == "Personal":
            self.note.setText(PERSONAL_MSG)
            self.save_btn.setEnabled(False)
        elif away_active():
            self.note.setText(AWAY_MSG)
            self.save_btn.setEnabled(False)
        elif not vw.table_ready(self._db):
            self.note.setText(MISSING_MSG)
            self.save_btn.setEnabled(False)
        elif several and not self.site_ok:
            self.note.setText(SITE_MSG)
            self.save_btn.setEnabled(False)
        elif not self.new_ok:
            self.note.setText(OLD_SHAPE_MSG)
        elif not self.dates:
            self.note.setText("No survey dates yet: this job has no dated rows.")
        self._base_note = self.note.text()
        self._refresh_note()

    def _add_unit(self, item):
        """Add the unit (or tidy the time) as soon as a cell is left (tab or Enter)."""
        f = FIELD_OF.get(item.column())
        if f is None:
            return
        new = vw.with_unit(vw.KIND_OF[f], item.text())
        if new != item.text():
            self.table.blockSignals(True)
            item.setText(new)
            self.table.blockSignals(False)
        self._mark_time(item)
        self._refresh_note()

    def _mark_time(self, item):
        """Flag a time that is not hh:mm (it is left as typed)."""
        f = FIELD_OF.get(item.column())
        if f is None or vw.KIND_OF[f] != "time":
            return
        bad = not vw.is_time_ok(item.text())
        self.table.blockSignals(True)
        item.setBackground(QColor(theme.GOLD_BG) if bad else QColor(Qt.GlobalColor.transparent))
        item.setToolTip("Not a time (hh:mm, 24-hour)." if bad else "")
        self.table.blockSignals(False)

    def _refresh_note(self):
        """The note line: the standing message, plus the dates whose time is not hh:mm."""
        bad = sorted({_dmy(self.dates[r]) for r in range(len(self.dates))
                      for c, f in FIELD_OF.items() if vw.KIND_OF[f] == "time"
                      and self.table.item(r, c) and not vw.is_time_ok(self.table.item(r, c).text())})
        warn = f"Time is not hh:mm on: {', '.join(bad)}." if bad else ""
        self.note.setText(" ".join(x for x in (self._base_note, warn) if x))

    def rows(self) -> List[Dict]:
        out = []
        for r, (iso, site) in enumerate(self.visits):
            row = {"date": iso}
            if self.site_ok:
                row[vw.SITE_COLUMN] = self._save_site.get((iso, site), site)
            for c, f in FIELD_OF.items():
                it = self.table.item(r, c)
                row[f] = it.text() if it else ""
            out.append(row)
        return out

    def _save(self):
        try:
            vw.save_weather(self.project, self.client, self.rows(), db=self._db)
        except Exception as e:
            QMessageBox.warning(self, "Visits & weather", f"Not saved: {e}")
            return
        self.accept()


class _HintDelegate(QStyledItemDelegate):
    """Shows the placeholder hint in the cell editor."""
    def createEditor(self, parent, option, index):
        ed = QStyledItemDelegate.createEditor(self, parent, option, index)
        if isinstance(ed, QLineEdit):
            ed.setPlaceholderText(vw.HINTS.get(FIELD_OF.get(index.column(), ""), ""))
        return ed
