"""
Examen — Assemblage Tab

Specific Assemblage Types (SATs) table with species counts, SQI,
% of national species pool, and Favourable Condition thresholds
where available.
"""

import json
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor
try:
    from Examen.presentation import SQI_TOOLTIP
    from Examen.workbook_export import _sqi_cell, PTT_NEAR, SQI_MIN_SPECIES
except ImportError:  # pragma: no cover
    from presentation import SQI_TOOLTIP
    from workbook_export import _sqi_cell, PTT_NEAR, SQI_MIN_SPECIES

from Examen.style import (BG, TEXT_HEADING, TEXT_SECONDARY, TEXT_MUTED, BORDER,
    SEPARATOR, MOSS_GREEN, AMBER)
from shared.text_sizes import font_css, qfont
from shared.rounding import ratio_half_up  # percentages round half up (3 Dec 2026)

THRESHOLDS_PATH = Path(__file__).parent / "sat_thresholds.json"
_thresholds_cache = None


def _load_thresholds():
    global _thresholds_cache
    if _thresholds_cache is not None:
        return _thresholds_cache
    if THRESHOLDS_PATH.exists():
        try:
            with open(THRESHOLDS_PATH, "r", encoding="utf-8") as f:
                _thresholds_cache = json.load(f)
        except (json.JSONDecodeError, OSError):
            _thresholds_cache = {}
    else:
        _thresholds_cache = {}
    return _thresholds_cache


class AssemblageTab(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self); layout.setContentsMargins(8, 12, 8, 8); layout.setSpacing(10)

        lbl = QLabel("Specific Assemblage Types (SATs)")
        lbl.setFont(qfont('body', "Segoe UI", QFont.Weight.Bold))
        lbl.setStyleSheet("color: " + TEXT_HEADING + ";"); layout.addWidget(lbl)

        info = QLabel("SATs represent ecologically restricted species assemblages indicative of "
                       "conservation value. Favourable Condition (FC) thresholds indicate the minimum "
                       "species count for SSSI-level quality.")
        info.setWordWrap(True)
        info.setStyleSheet("color: " + TEXT_SECONDARY + f"; font-size: {font_css('caption')};")
        layout.addWidget(info)

        self.table = QTableWidget(); self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Assemblage Type", "Species", "Scoring", "SQI", "% National Pool",
            "FC Threshold", "PtT %"])
        self.table.horizontalHeaderItem(3).setToolTip(SQI_TOOLTIP)    # the scale (E8)
        try:
            from Examen.workbook_export import NATIONAL_POOL_NOTE
        except ImportError:  # pragma: no cover
            from workbook_export import NATIONAL_POOL_NOTE
        self.table.horizontalHeaderItem(4).setToolTip(NATIONAL_POOL_NOTE)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(
            "QTableWidget { border: 1px solid " + BORDER + "; gridline-color: " + SEPARATOR + f"; font-size: {font_css('caption')}; }}"
            "QHeaderView::section { background: " + BG + "; border: none; border-bottom: 2px solid "
            + BORDER + f"; padding: 5px; font-weight: bold; font-size: {font_css('caption')}; color: " + TEXT_HEADING + "; }")
        layout.addWidget(self.table, 1)

        self.summary = QLabel("")
        self.summary.setStyleSheet("color: " + TEXT_MUTED + f"; font-size: {font_css('caption')};")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

    def set_result(self, result, ref_counts=None):
        from .habitat_tab import _load_reference_counts
        refs = _load_reference_counts()
        sat_refs = refs.get("sat", {})
        thresholds = _load_thresholds()

        sat_map = {s.label: s for s in result.sat_sqi}
        rows = []
        for sat_name in sorted(result.sat_counts.keys()):
            count = result.sat_counts[sat_name]
            sqi_r = sat_map.get(sat_name)
            total_in_pantheon = sat_refs.get(sat_name, 0)
            pct_pool = ratio_half_up(count, total_in_pantheon, 100, 1) if total_in_pantheon else 0
            threshold = thresholds.get(sat_name, {}).get("threshold", 0)
            ptt = ratio_half_up(count, threshold) if threshold else 0
            rows.append((sat_name, count, sqi_r, pct_pool, threshold, ptt))

        rows.sort(key=lambda x: -x[1])
        self.table.setRowCount(len(rows))
        favourable = []      # (name, species, required) -- the verdict with its evidence (E10)

        for i, (name, count, sqi_r, pct_pool, threshold, ptt) in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(name))
            ci = QTableWidgetItem(str(count)); ci.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 1, ci)

            if sqi_r:
                sc = QTableWidgetItem(str(sqi_r.species_with_sqs)); sc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, 2, sc)
                # The workbook's own cell (EXA15): withheld below SQI_MIN_SPECIES
                # scoring species, with the count shown instead, as on the
                # Habitats tab and in every export.
                cell = _sqi_cell(sqi_r)
                si = QTableWidgetItem(str(cell)); si.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if not isinstance(cell, int):
                    si.setForeground(QColor(TEXT_MUTED))
                    if sqi_r.species_with_sqs:
                        si.setToolTip(f"Fewer than {SQI_MIN_SPECIES} scoring species "
                                      f"({sqi_r.species_with_sqs}): SQI withheld, as Pantheon does")
                elif cell >= 150: si.setForeground(QColor(MOSS_GREEN))
                elif cell >= 125: si.setForeground(QColor(AMBER))
                self.table.setItem(i, 3, si)

            pi = QTableWidgetItem(f"{pct_pool}%" if pct_pool else "-")
            pi.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if pct_pool >= 21: pi.setForeground(QColor(MOSS_GREEN))
            elif pct_pool >= 10: pi.setForeground(QColor(AMBER))
            self.table.setItem(i, 4, pi)

            if threshold:
                ti = QTableWidgetItem(str(threshold)); ti.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, 5, ti)
                ptt_item = QTableWidgetItem(f"{ptt}%"); ptt_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if count >= threshold:
                    ptt_item.setForeground(QColor(MOSS_GREEN))
                    ptt_item.setFont(qfont('body_large', "Segoe UI", QFont.Weight.Bold))
                    favourable.append((name, count, threshold))
                    ptt_item.setToolTip(f"Favourable ({count} species, {threshold} required)")
                else:
                    if ptt >= PTT_NEAR: ptt_item.setForeground(QColor(AMBER))
                    ptt_item.setToolTip(f"Below Favourable ({count} species, {threshold} required)")
                self.table.setItem(i, 6, ptt_item)
            else:
                self.table.setItem(i, 5, QTableWidgetItem("-"))
                self.table.setItem(i, 6, QTableWidgetItem("-"))

        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        summary = f"{len(rows)} SATs represented"
        n_sten = getattr(result, "stenotopic_count", None)
        if n_sten is not None:
            summary += f"  |  {n_sten} stenotopic species (each counted once)"
        if favourable:
            summary += (f"  |  {len(favourable)} at Favourable Condition: "
                        + "; ".join(f"{n} ({c} species, {t} required)"
                                    for n, c, t in favourable))
        self.summary.setText(summary)
