"""
Commercial Reports Dashboard Component.

Provides embargo status tracking, project overview, and release management.

Managing a job (8 Oct 2026): click a project to see its records by survey year and
site. "Add records" opens Data Entry on that project's job -- reopened, or created if
none exists -- carrying the exact project, client and current embargo, so new records
always join the same project. "View / edit" opens Observation Data filtered to the
project; records are edited or deleted there, the one place that deletes.
"""

import sqlite3
from datetime import date

from PySide6.QtWidgets import (
    QScrollArea, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QDialog, QFormLayout, QComboBox,
    QDialogButtonBox, QCompleter, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont

from shared.display_format import dmy
from shared.db_open import connect_ro

from ...themes import theme
from ...core.config import TabColors, ButtonColors
from ...models.database import get_database
from .stat_widgets import StatCard
from shared.text_sizes import font_css


def species_count_sql(path: str, prefix: str = "") -> str:
    """COUNT(DISTINCT ...) of species following the species-counting switches (decision D1,
    11 Oct 2026): genus-only and other switched-off kinds left out, subspecies rolled up to
    their species (shared/species_counting.py). Record counts beside it stay COUNT(*)."""
    from shared.species_counting import counted_clause, species_key_expr
    keep = counted_clause("observations", prefix, db=path)
    sk = species_key_expr("observations", prefix, db=path)
    return f"COUNT(DISTINCT CASE WHEN {prefix}species_tvk IS NOT NULL{keep} THEN {sk} END)"


def release_scope(project, client, year):
    """WHERE clause and params for ONE table row's embargoed records: project, client and
    survey year exactly as the row groups them (NULL stays NULL), and only records whose
    status is Active or Expired. Records with no status (NULL or '') are never touched."""
    where = ["record_type = 'Commercial'", "substr(date, 1, 4) = ?",
             "embargo_status IN ('Active', 'Expired')"]
    params = [str(year)]
    for col, val in (("project_name", project), ("client", client)):
        if val is None:
            where.append(f"{col} IS NULL")
        else:
            where.append(f"{col} = ?")
            params.append(val)
    return " AND ".join(where), params


def count_embargoed(conn, project, client, year):
    """How many records Release would change for this row."""
    where, params = release_scope(project, client, year)
    return conn.execute(f"SELECT COUNT(*) FROM observations WHERE {where}", params).fetchone()[0]


def live_embargo(conn, project, client, year, today):
    """(M, latest end date): how many of this row's releasable records are still under an
    embargo that has not ended (Active, embargo_until after `today`), and the latest end date."""
    where, params = release_scope(project, client, year)
    m, latest = conn.execute(
        f"SELECT COUNT(*), MAX(embargo_until) FROM observations WHERE {where} "
        "AND embargo_status = 'Active' AND embargo_until > ?", (*params, today)).fetchone()
    return m, latest


def release_embargoed(conn, project, client, year):
    """Mark this row's embargoed records Released. Returns the number changed
    (cursor.rowcount); the caller commits."""
    where, params = release_scope(project, client, year)
    cur = conn.execute(
        f"UPDATE observations SET embargo_status = 'Released' WHERE {where}", params)
    return cur.rowcount



def _centred(widget):
    """Wrap a cell widget so it keeps its own size, centred in the table cell."""
    holder = QWidget()
    lay = QHBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)   # the table's item padding already insets the cell
    lay.setSpacing(0)
    # Full cell height (less a small margin), its own width: never squashed flat.
    widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
    lay.addStretch(1)
    lay.addWidget(widget)
    lay.addStretch(1)
    return holder

class EditProjectDialog(QDialog):
    """New project name and client for one project, with existing names to pick from."""

    def __init__(self, project, client, projects, clients, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit project / client")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        intro = QLabel(f"Change the project or client on every record of "
                       f"\u201c{project or '(no project)'}\u201d"
                       + (f" ({client})" if client else "") + ".")
        intro.setWordWrap(True)
        form.addRow(intro)
        self.cmb_project = self._picker(projects, project)
        self.cmb_client = self._picker(clients, client)
        form.addRow("Project", self.cmb_project)
        form.addRow("Client", self.cmb_client)
        self.err = QLabel("")
        self.err.setStyleSheet(f"color: {theme().get('danger_text')};")
        form.addRow("", self.err)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    @staticmethod
    def _picker(names, current):
        cmb = QComboBox()
        cmb.setEditable(True)
        cmb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        cmb.addItems([""] + list(names))
        cmb.setCurrentText(current or "")
        comp = QCompleter(list(names), cmb)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        cmb.setCompleter(comp)
        return cmb

    def _accept(self):
        if not self.cmb_project.currentText().strip():
            self.err.setText("A commercial project needs a name.")
            return
        self.accept()

    def values(self):
        return (" ".join(self.cmb_project.currentText().split()),
                " ".join(self.cmb_client.currentText().split()))


class CommercialReportsDashboard(QScrollArea):
    """Dashboard for commercial data management and embargo tracking."""

    report_requested = Signal(str)
    add_records_requested = Signal(str, str, str)   # project, client, embargo_until ('' = none)
    view_project_requested = Signal(str, str)       # project, client

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = None
        self._initialized = False
        self._setup_ui()

    def _setup_ui(self):
        t = theme()
        self.setWidgetResizable(True)
        self.setStyleSheet(
            f"QScrollArea {{ border: none; background-color: {t.get('background')}; }}"
        )

        container = QWidget()
        self.setWidget(container)
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(32, 24, 32, 32)
        self._layout.setSpacing(16)

        # Alert banner (hidden by default)
        self._alert_frame = QFrame()
        self._alert_frame.setVisible(False)
        self._alert_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {t.get('embargo_alert_bg')};
                border: 1px solid {t.get('embargo_alert_border')};
                border-radius: 6px;
                padding: 12px;
            }}
        """)
        alert_layout = QHBoxLayout(self._alert_frame)
        alert_layout.setContentsMargins(16, 12, 16, 12)

        self._alert_label = QLabel()
        self._alert_label.setWordWrap(True)
        self._alert_label.setStyleSheet(
            f"color: {t.get('embargo_expired')}; font-size: {font_css('body')}; font-weight: bold; border: none;"
        )
        alert_layout.addWidget(self._alert_label, 1)

        self._layout.addWidget(self._alert_frame)

        # Header
        header = QLabel("Commercial Data Management")
        header.setStyleSheet(
            f"color: {t.get('text_heading')}; font-size: {font_css('title')}; font-weight: bold;"
        )
        self._layout.addWidget(header)

        # Summary cards row
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)

        self._active_card = StatCard("Active Embargoes", "0", "projects under embargo",
                                     TabColors.COMMERCIAL)
        cards_layout.addWidget(self._active_card)

        self._expired_card = StatCard("Expired Embargoes", "0", "ready to release",
                                      t.get('embargo_expired'))
        cards_layout.addWidget(self._expired_card)

        self._released_card = StatCard("Released", "0", "uploaded to iRecord",
                                       t.get('success'))
        cards_layout.addWidget(self._released_card)

        self._total_card = StatCard("Total Commercial", "0", "records",
                                    TabColors.COMMERCIAL)
        cards_layout.addWidget(self._total_card)

        self._layout.addLayout(cards_layout)

        # Project breakdown table — collapsible
        self._table_toggle = QPushButton("▼  Project Embargo Status")
        self._table_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._table_toggle.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {t.get('text_heading')};
                font-size: {font_css('body')};
                font-weight: bold;
                text-align: left;
                padding: 4px 0;
            }}
            QPushButton:hover {{
                color: {TabColors.COMMERCIAL};
            }}
        """)
        self._table_toggle.clicked.connect(self._toggle_table)
        self._table_expanded = True
        self._layout.addWidget(self._table_toggle)

        self._table = QTableWidget()
        self._table.setColumnCount(7)
        self._table.setHorizontalHeaderLabels([
            "Project", "Client", "Records", "Species",
            "Embargo Status", "Expires", "Action"
        ])
        # The Project column takes the spare width; the Action column stays button-sized.
        self._table.horizontalHeader().setStretchLastSection(False)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(0, 180)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(2, 70)
        self._table.setColumnWidth(3, 70)
        self._table.setColumnWidth(4, 120)
        self._table.setColumnWidth(5, 100)
        self._table.setColumnWidth(6, 120)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setStyleSheet(f"""
            QTableWidget {{
                border: 1px solid {t.get('border')};
                border-radius: 6px;
                background-color: {t.get('surface')};
                gridline-color: {t.get('border')};
            }}
            QTableWidget::item {{
                padding: 6px 8px;
            }}
            QHeaderView::section {{
                background-color: {t.get('surface_alt')};
                padding: 8px;
                border: none;
                border-bottom: 1px solid {t.get('border')};
                font-weight: 600;
            }}
        """)
        self._table.setMinimumHeight(250)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.itemSelectionChanged.connect(self._on_project_selected)
        # stretch 1: the project list fills the free space instead of stopping half way (17 Nov 2026)
        self._layout.addWidget(self._table, 1)

        # ---- the selected project: its records, and what to do with them ----
        self._detail = QFrame()
        self._detail.setVisible(False)
        self._detail.setStyleSheet(
            f"QFrame#detail {{ background-color: {t.get('surface')}; "
            f"border: 1px solid {t.get('border')}; border-radius: 6px; }}")
        self._detail.setObjectName("detail")
        dl = QVBoxLayout(self._detail)
        dl.setContentsMargins(16, 12, 16, 12)
        dl.setSpacing(8)
        head = QHBoxLayout()
        self._detail_title = QLabel("")
        self._detail_title.setStyleSheet(
            f"color: {t.get('text_heading')}; font-size: {font_css('body')}; font-weight: bold; border: none;")
        head.addWidget(self._detail_title, 1)
        self._btn_rename = QPushButton("Edit project / client\u2026")
        self._btn_view = QPushButton("View / edit in Observation Data")
        self._btn_add = QPushButton("Add records\u2026")
        for b, primary in ((self._btn_rename, False), (self._btn_view, False), (self._btn_add, True)):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ background-color: {ButtonColors.PRIMARY if primary else 'transparent'};"
                f" color: {'white' if primary else TabColors.COMMERCIAL};"
                f" border: 1px solid {ButtonColors.PRIMARY if primary else TabColors.COMMERCIAL};"
                f" border-radius: 4px; padding: 5px 12px; font-size: {font_css('small')}; }}")
            head.addWidget(b)
        self._btn_view.setToolTip("Open Observation Data showing only this project's records. "
                                  "Edit or delete records there.")
        self._btn_add.setToolTip("Open Data Entry on this project's job (reopened, or created), "
                                 "with the same project, client and embargo.")
        self._btn_rename.setToolTip("Rename the project or change its client on every record -- "
                                    "yours, contributed records and Data Entry jobs. Backed up first.")
        self._btn_rename.clicked.connect(self._on_rename_project)
        self._btn_view.clicked.connect(self._on_view_project)
        self._btn_add.clicked.connect(self._on_add_records)
        dl.addLayout(head)
        self._detail_summary = QLabel("")
        self._detail_summary.setWordWrap(True)
        self._detail_summary.setStyleSheet(f"color: {t.get('text_muted')}; font-size: {font_css('small')}; border: none;")
        dl.addWidget(self._detail_summary)
        self._detail_table = QTableWidget(0, 7)
        self._detail_table.setHorizontalHeaderLabels(
            ["Year", "Site", "Records", "Species", "First", "Last", "Embargo"])
        self._detail_table.verticalHeader().setVisible(False)
        self._detail_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._detail_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._detail_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._detail_table.setMinimumHeight(160)
        dl.addWidget(self._detail_table)
        self._layout.addWidget(self._detail)
        self._selected_project = None    # (project, client, embargo_until)

        self._layout.addStretch()

    def refresh(self, observation_model=None):
        """Refresh the dashboard with current data."""
        db = get_database()
        if not db:
            return

        conn = None
        try:
            main_path = (db.get_main_path() if hasattr(db, 'get_main_path')
                         else str(db._main_db_path))
            conn = connect_ro(main_path)
            today = date.today().isoformat()
            nsp = species_count_sql(main_path)

            # One row per project and survey year (17 Nov 2026): a job surveyed
            # in two years (Bicester Graven Hill 2023, 2025) stays two rows.
            # Within a row, records are grouped by embargo setting and folded
            # together, so a few un-embargoed records (e.g. app records already
            # on iRecord) are noted beside the status instead of making a second
            # row. Species follow the counting switches; records are all.
            groups = conn.execute("""
                SELECT project_name, client, substr(date, 1, 4), embargo_status, embargo_until, COUNT(*)
                FROM observations
                WHERE record_type = 'Commercial'
                GROUP BY project_name, client, substr(date, 1, 4), embargo_status, embargo_until
            """).fetchall()
            species = {(p, c, y): n for p, c, y, n in conn.execute(f"""
                SELECT project_name, client, substr(date, 1, 4), {nsp}
                FROM observations
                WHERE record_type = 'Commercial'
                GROUP BY project_name, client, substr(date, 1, 4)
            """)}

            # Calculate summaries
            active_projects = 0
            active_records = 0
            expired_projects = 0
            expired_records = 0
            released_projects = 0
            released_records = 0
            total_records = 0
            no_embargo_records = 0

            rank = {"Under Embargo": 0, "EXPIRED": 1, "Released": 2, "No Embargo": 3}
            merged = {}      # (project, client, year): {kind: [records, latest until, raw status]}
            for proj, client, year, status, until, records in groups:
                total_records += records
                if status == "Active" and until and until > today:
                    kind = "Under Embargo"
                    active_records += records
                elif status == "Active" and until and until <= today:
                    kind = "EXPIRED"
                    expired_records += records
                elif status == "Released":
                    kind = "Released"
                    released_records += records
                else:
                    kind = "No Embargo"
                    no_embargo_records += records
                k = merged.setdefault((proj, client, year or ""), {}).setdefault(kind, [0, "", status or ""])
                k[0] += records
                k[1] = max(k[1], until or "")

            years = {}
            for proj, client, year in merged:
                years.setdefault((proj, client), set()).add(year)
            table_rows = []
            for (proj, client, year), kinds in merged.items():
                main = min(kinds, key=lambda x: rank[x])
                if main == "Under Embargo":
                    active_projects += 1
                elif main == "EXPIRED":
                    expired_projects += 1
                elif main == "Released":
                    released_projects += 1
                others = [f"{kinds[x][0]:,} {x.lower() if x != 'EXPIRED' else 'expired'}"
                          for x in sorted(kinds, key=lambda x: rank[x]) if x != main]
                others = [o.replace("no embargo", "not embargoed") for o in others]
                display_status = main + (f" ({', '.join(others)})" if others else "")
                label = proj or "(no project)"
                if len(years[(proj, client)]) > 1 and year:
                    label += f" ({year})"          # display only; the project name stays in UserRole
                table_rows.append((
                    label, client or "", sum(v[0] for v in kinds.values()),
                    species.get((proj, client, year), 0), display_status, kinds[main][1], kinds[main][2], main,
                    proj, year, client,       # raw (None stays None): Release matches IS NULL
                ))
            table_rows.sort(key=lambda r: (rank[r[7]], r[0].lower()))

            conn.close()
            conn = None

            # Update cards
            self._active_card.set_value(
                str(active_projects),
                f"{active_records:,} records under embargo"
            )
            self._expired_card.set_value(
                str(expired_projects),
                f"{expired_records:,} records ready to release"
            )
            self._released_card.set_value(
                str(released_projects),
                f"{released_records:,} records released"
            )
            self._total_card.set_value(
                f"{total_records:,}",
                "commercial records"
            )

            # Alert banner
            if expired_projects > 0:
                self._alert_label.setText(
                    f"⚠ {expired_projects} project(s) with {expired_records:,} records "
                    f"have expired embargo periods — ready for iRecord upload. "
                    f"Export to iRecord, then click 'Release' below."
                )
                self._alert_frame.setVisible(True)
            else:
                self._alert_frame.setVisible(False)

            # Populate table
            self._table.setRowCount(len(table_rows))
            keep = self._selected_project
            self._table.blockSignals(True)
            for row_idx, (proj, client, records, species, status_text, until, raw_status, status, raw_proj, row_year, raw_client) in enumerate(table_rows):
                name_item = QTableWidgetItem(proj)
                # the raw names: "(no project)" is display only
                name_item.setData(Qt.ItemDataRole.UserRole, (raw_proj, raw_client))
                self._table.setItem(row_idx, 0, name_item)
                self._table.setItem(row_idx, 1, QTableWidgetItem(client))

                records_item = QTableWidgetItem(str(records))
                records_item.setTextAlignment(Qt.AlignCenter)
                self._table.setItem(row_idx, 2, records_item)

                species_item = QTableWidgetItem(str(species))
                species_item.setTextAlignment(Qt.AlignCenter)
                self._table.setItem(row_idx, 3, species_item)

                status_item = QTableWidgetItem(status_text)
                status_item.setTextAlignment(Qt.AlignCenter)
                if status == "EXPIRED":
                    status_item.setForeground(QColor(theme().get('embargo_expired')))
                    status_item.setFont(QFont("", -1, QFont.Weight.Bold))
                elif status == "Under Embargo":
                    status_item.setForeground(QColor(TabColors.COMMERCIAL))
                elif status == "Released":
                    status_item.setForeground(QColor(theme().get('embargo_released')))
                self._table.setItem(row_idx, 4, status_item)

                self._table.setItem(row_idx, 5, QTableWidgetItem(until))

                # Action button
                if status == "EXPIRED" or status == "Under Embargo":
                    btn = QPushButton("Release")
                    btn.setCursor(Qt.CursorShape.PointingHandCursor)
                    btn.setStyleSheet(f"""
                        QPushButton {{
                            background-color: {ButtonColors.PRIMARY};
                            color: {theme().get('primary_text')};
                            border: none;
                            border-radius: 4px;
                            padding: 0px 14px;
                            font-size: {font_css('caption')};
                        }}
                        QPushButton:hover {{
                            background-color: {theme().get('success_hover')};
                        }}
                    """)
                    btn.clicked.connect(
                        lambda checked, p=raw_proj, c=raw_client, y=row_year:
                        self._release_project(p, c, y)
                    )
                    self._table.setCellWidget(row_idx, 6, _centred(btn))
                elif status == "Released":
                    released_label = QLabel("✓ Released")
                    released_label.setAlignment(Qt.AlignCenter)
                    released_label.setStyleSheet(
                        f"color: {theme().get('embargo_released')}; font-size: {font_css('caption')}; border: none;"
                    )
                    self._table.setCellWidget(row_idx, 6, released_label)
            self._table.blockSignals(False)
            if keep:                       # keep the open project open across a refresh
                self._show_project(keep[0], keep[1])

        except Exception as e:
            print(f"[CommercialReports] Error refreshing: {e}")
            import traceback
            traceback.print_exc()
        finally:
            if conn is not None:
                conn.close()

    # ---- project detail -------------------------------------------------
    def _main_path(self):
        db = get_database()
        if not db:
            return None
        return db.get_main_path() if hasattr(db, 'get_main_path') else str(db._main_db_path)

    def _on_project_selected(self):
        r = self._table.currentRow()
        item = self._table.item(r, 0) if r >= 0 else None
        if item is None:
            return
        project, client = item.data(Qt.ItemDataRole.UserRole) or ("", "")
        self._show_project(project, client)

    def _show_project(self, project: str, client: str):
        """Fill the detail panel for one project + client: records by survey year and site."""
        path = self._main_path()
        if not path:
            return
        where = ("record_type = 'Commercial' AND COALESCE(project_name,'') = ? "
                 "AND COALESCE(client,'') = ?")
        params = (project or "", client or "")
        try:
            nsp_sql = species_count_sql(path)
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            rows = conn.execute(f"""
                SELECT substr(date,1,4), COALESCE(NULLIF(TRIM(site_name),''), '(no site)'),
                       COUNT(*), {nsp_sql}, MIN(date), MAX(date),
                       MAX(CASE WHEN embargo_status='Active' THEN embargo_until END),
                       SUM(embargo_status='Released')
                FROM observations WHERE {where}
                GROUP BY 1, 2 ORDER BY 1 DESC, 2""", params).fetchall()
            n, nsp = conn.execute(
                f"SELECT COUNT(*), {nsp_sql} FROM observations WHERE {where}",
                params).fetchone()
            emb = conn.execute(
                f"SELECT MAX(embargo_until) FROM observations WHERE {where} "
                "AND embargo_status='Active' AND embargo_until > ?",
                (*params, date.today().isoformat())).fetchone()[0]
            conn.close()
        except sqlite3.Error as e:
            print(f"[CommercialReports] project detail failed: {e}")
            return

        self._selected_project = (project or "", client or "", emb or "")
        self._detail_title.setText((project or "(no project)") + (f"  \u2014  {client}" if client else ""))
        years = sorted({r[0] for r in rows if r[0]}, reverse=True)
        self._detail_summary.setText(
            f"{n:,} record{'s' if n != 1 else ''}, {nsp:,} species, {len(rows)} site-year"
            f"{'s' if len(rows) != 1 else ''}"
            + (f" across {', '.join(years)}" if years else "")
            + (f".  Embargoed until {dmy(emb)}." if emb else ".  No embargo in force."))
        self._detail_table.setRowCount(len(rows))
        for i, (yr, site, cnt, sp, first, last, until, released) in enumerate(rows):
            emb_txt = (f"until {dmy(until)}" if until else
                       "Released" if released else "none")
            for c, v in enumerate([yr or "", site, f"{cnt:,}", f"{sp:,}", dmy(first), dmy(last), emb_txt]):
                it = QTableWidgetItem(v)
                if c in (0, 2, 3, 4, 5):
                    it.setTextAlignment(Qt.AlignCenter)
                self._detail_table.setItem(i, c, it)
        self._detail_table.resizeColumnsToContents()
        self._detail_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._btn_add.setEnabled(bool(project))   # a job needs a project name
        self._detail.setVisible(True)

    def _on_add_records(self):
        if self._selected_project and self._selected_project[0]:
            self.add_records_requested.emit(*self._selected_project)

    def _on_rename_project(self):
        """Change project and/or client across observations, contributed records and jobs."""
        if not self._selected_project:
            return
        from shared import project_rename as pr
        old_p, old_c = self._selected_project[0], self._selected_project[1]
        path = self._main_path()
        if not path:
            return
        try:
            ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            names = ro.execute(
                "SELECT DISTINCT TRIM(project_name), TRIM(COALESCE(client,'')) FROM observations "
                "WHERE record_type='Commercial' AND COALESCE(TRIM(project_name),'')!=''").fetchall()
            before = pr.plan(ro, old_p, old_c)
            ro.close()
        except sqlite3.Error as e:
            QMessageBox.warning(self, "Edit project", f"Could not read the records:\n{e}")
            return
        projects = sorted({p for p, _ in names}, key=str.casefold)
        clients = sorted({c for _, c in names if c}, key=str.casefold)
        dlg = EditProjectDialog(old_p, old_c, projects, clients, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_p, new_c = dlg.values()
        if (new_p, new_c) == ((old_p or "").strip(), (old_c or "").strip()):
            return
        ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        clash = pr.plan(ro, new_p, new_c)
        ro.close()
        label = {"observations": "own records", "contributed_observations": "contributed records",
                 "entry_jobs": "Data Entry job(s)", "visit_weather": "visit weather row(s)",
                 "benchmark_choices": "benchmark choice(s)",
                 "status_downgrade_overrides": "status-mark override(s)"}
        lines = [f"  {before[t]:,} {label[t]}" for t in before if before[t]]
        msg = (f"Change\n  {old_p or '(no project)'}" + (f"  \u2014  {old_c}" if old_c else "")
               + f"\nto\n  {new_p}" + (f"  \u2014  {new_c}" if new_c else "  (no client)")
               + "\n\non:\n" + "\n".join(lines))
        if clash.get("observations") or clash.get("contributed_observations"):
            msg += (f"\n\n\u26a0 {clash.get('observations', 0) + clash.get('contributed_observations', 0):,} "
                    "records already carry that project and client. The two will MERGE into one "
                    "project in Examen and here.")
        msg += "\n\nObservatum is backed up first."
        if QMessageBox.question(self, "Edit project / client", msg,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        from shared.away_mode import away_active
        if away_active():
            QMessageBox.warning(self, "Edit project",
                                "This is a read-only copy (away mode), so nothing was changed. "
                                "Make the change on the desktop.")
            return
        try:
            from shared.backup_service import backup_main_only
            from shared.backup_service import backup_databases
            if not backup_main_only("pre-project-rename") or not backup_databases(
                    ("EXAMEN_DB",), "pre-project-rename", keep=True):
                QMessageBox.warning(self, "Edit project", "The backup failed, so nothing was changed.")
                return
        except Exception as e:
            QMessageBox.warning(self, "Edit project", f"Backup unavailable, so nothing was changed.\n{e}")
            return
        try:
            import paths
            conn = sqlite3.connect(path)
            ex = sqlite3.connect(str(paths.EXAMEN_DB)) if paths.EXAMEN_DB.exists() else None
            try:
                done = pr.rename(conn, (old_p, old_c), (new_p, new_c), examen_conn=ex)
            finally:
                conn.close()
                if ex is not None:
                    ex.close()
        except pr.PartialRename as e:
            self.refresh()
            QMessageBox.warning(self, "Edit project", str(e))
            return
        except (sqlite3.Error, ValueError) as e:
            QMessageBox.warning(self, "Edit project", f"Nothing was changed:\n{e}")
            return
        self._selected_project = (new_p, new_c, self._selected_project[2])
        self.refresh()
        QMessageBox.information(
            self, "Edit project / client",
            "Updated " + ", ".join(f"{n:,} {label[t]}" for t, n in done.items() if n) + ".")

    def _on_view_project(self):
        if self._selected_project:
            self.view_project_requested.emit(self._selected_project[0], self._selected_project[1])

    def _toggle_table(self):
        """Toggle the project table visibility."""
        self._table_expanded = not self._table_expanded
        self._table.setVisible(self._table_expanded)
        arrow = "▼" if self._table_expanded else "▶"
        self._table_toggle.setText(f"{arrow}  Project Embargo Status")

    def _release_project(self, project_name, client, year):
        """Mark the embargoed records of ONE table row (project, client, survey year) as Released."""
        year = (str(year).strip() if year else "")
        if not year:
            QMessageBox.warning(self, "Release Embargo",
                                "This row has no survey year, so nothing was released.")
            return
        label = project_name or "(no project)"
        try:
            main_path = self._main_path()
            if not main_path:
                return
            ro = connect_ro(main_path)
            try:
                n = count_embargoed(ro, project_name, client, year)
                live_n, live_until = live_embargo(ro, project_name, client, year,
                                                  date.today().isoformat())
            finally:
                ro.close()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not read the records: {e}")
            return
        if n == 0:
            QMessageBox.information(
                self, "Release Embargo",
                f"There are no embargoed records of '{label}' ({client or 'no client'}, {year}) "
                "to release.")
            return

        reply = QMessageBox.question(
            self,
            "Release Embargo",
            f"Mark the {n:,} embargoed records of '{label}' ({client or 'no client'}, {year}) "
            f"as Released \u2014 cleared for upload to iRecord? (Species on the Sensitive "
            f"species list stay held back.)"
            + (f"\n\n({live_n:,} of them are still under embargo until {dmy(live_until)}.)"
               if live_n else ""),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            from shared.backup_service import backup_main_only
            if not backup_main_only("pre-embargo-release"):
                QMessageBox.warning(self, "Release Embargo",
                                    "The backup failed, so nothing was changed.")
                return
            from shared.db_open import connect_rw
            conn = connect_rw(main_path)         # refused in away mode (the message below)
            try:
                updated = release_embargoed(conn, project_name, client, year)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

            QMessageBox.information(
                self, "Embargo Released",
                f"{updated:,} records of '{label}' ({client or 'no client'}, {year}) "
                f"are now Released."
            )

            self.refresh()

        except Exception as e:
            QMessageBox.critical(
                self, "Error",
                f"Failed to release embargo: {e}"
            )

    def apply_theme(self):
        t = theme()
        self.setStyleSheet(
            f"QScrollArea {{ border: none; background-color: {t.get('background')}; }}"
        )
