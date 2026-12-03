"""sample_fields -- the "how it was found" fields of a record, for the Edit Observation dialog.

Sex, stage and method choose from the shared lists (shared/vocab). A record whose stored value
is not on the list keeps it: it is offered as an extra choice marked "(not on list)", so
opening and saving never changes it by accident. Quantity, sub-location (the area within the
site, e.g. "Parcel 4") and trap ("Pitfall 1", "FIT 3") are typed; the trap name is written the
standard way (vocab.tidy_trap). A field left blank is stored as NULL. (Round B, 3 Dec 2026.)
"""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QLineEdit, QWidget

from shared.text_sizes import font_css
from shared.vocab import SAMPLE_METHOD_OPTIONS, SEX_CHOICES, STAGE_OPTIONS, standard, tidy_trap

from ...themes import theme
from ..components.filter_styles import get_combo_style

OFF_LIST = " (not on list)"
FIELDS = ("sex", "stage", "method", "quantity", "sub_location", "trap_number")
_CHOICES = {"sex": SEX_CHOICES, "stage": STAGE_OPTIONS, "method": SAMPLE_METHOD_OPTIONS}
_VOCAB_FIELD = {"sex": "sex", "stage": "stage", "method": "method"}
_LABELS = {"sex": "Sex", "stage": "Stage", "method": "Method", "quantity": "Quantity",
           "sub_location": "Sub-location", "trap_number": "Trap"}
_HINTS = {"quantity": "e.g. 3", "sub_location": "e.g. Parcel 4", "trap_number": "e.g. Pitfall 1"}


def _blank_to_none(v) -> Optional[str]:
    s = "" if v is None else " ".join(str(v).split())
    return s or None


class SampleFields(QWidget):
    """Two columns of labelled fields; values() gives {field: value or None}."""

    def __init__(self, parent=None, accent: str = ""):
        super().__init__(parent)
        t = theme()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        label_css = (f"font-size: {font_css('caption')}; font-weight: 600; "
                     f"color: {t.get('text_secondary')};")
        edit_css = (f"QLineEdit {{ border: 1px solid {t.get('border')}; border-radius: "
                    f"{t.get('radius_sm')}; padding: 8px; font-size: {font_css('body')}; }}"
                    f"QLineEdit:focus {{ border-color: {accent or t.get('border')}; }}")
        self._widgets: Dict[str, QWidget] = {}
        for i, f in enumerate(FIELDS):
            row, col = (i // 2) * 2, i % 2
            lab = QLabel(_LABELS[f])
            lab.setStyleSheet(label_css)
            grid.addWidget(lab, row, col)
            if f in _CHOICES:
                w = QComboBox()
                w.addItems(list(_CHOICES[f]))
                w.setStyleSheet(get_combo_style())
            else:
                w = QLineEdit()
                w.setPlaceholderText(_HINTS[f])
                w.setStyleSheet(edit_css)
            w.setMinimumHeight(36)
            w.setObjectName(f"sample_{f}")
            grid.addWidget(w, row + 1, col)
            self._widgets[f] = w

    def widget(self, field: str) -> QWidget:
        return self._widgets[field]

    def set_values(self, record: Dict) -> None:
        """Show the record's values. A list value in another case ('adult') selects the list
        entry; only a value not on the list at all is added, marked OFF_LIST. What was shown is
        remembered, so a field left alone is saved exactly as stored (review 3 Dec 2026)."""
        self._original: Dict[str, object] = {}
        self._shown: Dict[str, str] = {}
        for f, w in self._widgets.items():
            v = record.get(f)
            self._original[f] = v
            text = "" if v is None else str(v)
            if isinstance(w, QComboBox):
                i = w.findText(standard(_VOCAB_FIELD[f], text))
                if i < 0 and text.strip():
                    w.addItem(text + OFF_LIST, text)       # kept as stored
                    i = w.count() - 1
                w.setCurrentIndex(max(i, 0))
            else:
                w.setText(text)
            self._shown[f] = self._current(f)

    def _current(self, f: str) -> str:
        w = self._widgets[f]
        if isinstance(w, QComboBox):
            data = w.currentData()
            return data if isinstance(data, str) else w.currentText()
        return w.text()

    def values(self) -> Dict[str, Optional[str]]:
        """{field: value or None}; a field not touched since set_values gives the stored value."""
        out = {}
        original = getattr(self, "_original", {})
        shown = getattr(self, "_shown", {})
        for f in self._widgets:
            cur = self._current(f)
            if f in shown and cur == shown[f]:
                out[f] = original.get(f)               # untouched: exactly as stored
                continue
            out[f] = _blank_to_none(cur)
            if f == "trap_number" and out[f]:
                out[f] = tidy_trap(out[f])
            if f == "quantity" and out[f] is not None and quantity_problem(out[f]) is None:
                out[f] = int(out[f])
        return out

    def problem(self) -> Optional[str]:
        """Why the values can't be saved (a quantity that is not a whole number of 1 or more),
        or None."""
        return quantity_problem(self.values()["quantity"])


def quantity_problem(value) -> Optional[str]:
    """None for blank or a whole number of 1 or more; otherwise the message. Examen counts
    individuals from it, so text such as 'c.5' is not stored (review 3 Dec 2026)."""
    if value is None or str(value).strip() == "":
        return None
    s = str(value).strip()
    if s.isdigit() and int(s) >= 1:
        return None
    return f"Quantity must be a whole number of 1 or more (not '{s}')."


__all__ = ["SampleFields", "FIELDS", "OFF_LIST", "quantity_problem"]
