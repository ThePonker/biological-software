"""person_row -- a recorder / determiner row in a record detail dialog, by the People list
(stage 1, 2 Dec 2026). One copy, used by record_detail_dialog and scheme_record_detail_dialog.

Display only: the standard name is shown, with the stored text beside it when different.
Editing and saving keep reading and writing the stored value.
"""
from PySide6.QtWidgets import QLabel

from shared.text_sizes import font_css
from src.themes import theme


def shown_name(stored: str) -> str:
    """The People list's standard form of the stored text; the stored text itself when the list
    is not set up, knows nobody in it, or cannot be read."""
    from shared.people import People
    try:
        from src.models.database import get_database
        return People.load_with(lambda q, p=(): get_database().execute_main(q, p)).standard(stored) or stored
    except Exception:
        return stored


def add_person_row(dialog, layout, label: str, stored: str) -> None:
    """Add the row through the dialog's own _add_label_value_row, then the muted '(stored as: …)'."""
    shown = shown_name(stored)
    dialog._add_label_value_row(layout, label, shown)
    if shown == stored:
        return
    row = layout.itemAt(layout.count() - 1).layout()
    if row is None:
        return
    note = QLabel(f"(stored as: {stored})")
    note.setStyleSheet(f"color: {theme().get('text_muted')}; font-size: {font_css('caption')};")
    row.insertWidget(row.count() - 1, note)      # before the closing stretch
