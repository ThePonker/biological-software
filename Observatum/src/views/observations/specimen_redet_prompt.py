"""Ask whether a re-determined record's linked specimens follow it (F129, Wil 30 Nov 2026).

Called from the Observation tab's edit save, after the record is saved and before its photos
follow the new name (shared/photo_files.follow_redet moves a specimen's photos only once the
specimen carries the new name, so the specimen is updated first).
"""
from PySide6.QtWidgets import QMessageBox

from shared.specimen_redet import follow_record, linked_to_update


def offer(parent, conn, record_id: int, new_species: str, with_determiner: bool) -> int:
    """Ask, and update the specimens if Wil says yes. Returns how many were updated. Never
    raises: the record is already saved, and a failure here is shown, not hidden."""
    try:
        linked = linked_to_update(conn, record_id)
        if not linked:
            return 0
        n = len(linked)
        olds = sorted({name for _, name in linked if name})
        box = QMessageBox(parent)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Linked specimen")
        box.setText(f"This record has {n} linked specimen{'s' if n != 1 else ''} still named "
                    f"<i>{', '.join(olds) or 'something else'}</i>.")
        box.setInformativeText(
            f"Update {'them' if n != 1 else 'it'} to <i>{new_species}</i> too"
            + (" (and the new determiner)" if with_determiner else "") + "?<br><br>"
            "Specimen ids: " + ", ".join(str(i) for i, _ in linked))
        yes = box.addButton("Update specimen" + ("s" if n != 1 else ""), QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Leave as it is", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(yes)
        box.exec()
        if box.clickedButton() is not yes:
            return 0
        return follow_record(conn, record_id, [i for i, _ in linked], with_determiner)
    except Exception as e:  # noqa: BLE001 -- the record is saved; say what was not done
        print(f"[ObservationTab] linked specimen not updated: {e}")
        QMessageBox.warning(parent, "Specimen not updated",
                            f"The record was saved, but its linked specimen could not be updated:\n\n{e}")
        return 0
