"""
Observation Detail Mixin

Handles record detail dialog display and navigation for ObservationTab.
"""

from typing import Dict

from ..dialogs.sample_fields import FIELDS as SAMPLE_FIELDS

# Edit fields stored as NULL when cleared by hand (deep dive 2 Dec 2026: '' was stored)
CLEARABLE = frozenset({"site_name", "recorder", "determiner", "comment"})

# What follows from a record's species, written with a re-determination (24 Oct 2026)
REDET_TAXONOMY_FIELDS = ("taxon_rank", "kingdom", "taxon_group", "order_name", "family",
                         "superfamily", "subfamily", "taxonomic_sort_key", "common_name")


def redet_taxonomy_fields(tvk, uksi_path=None) -> Dict:
    """{taxon_rank, kingdom, taxon_group, order_name, family, superfamily, subfamily,
    taxonomic_sort_key, common_name} for a TVK, from the same two functions the importers and Data Entry's commit use
    (shared.taxon_groups.taxonomy_for_tvks and shared.import_core.taxonomy_for_tvks).
    {} when the TVK is not in UKSI. Raises when UKSI cannot be read."""
    if not tvk:
        return {}
    from shared.taxon_groups import taxonomy_for_tvks as group_taxonomy
    from shared.import_core import taxonomy_for_tvks as sort_taxonomy
    g = group_taxonomy([tvk], uksi_path).get(tvk)
    if not g:
        return {}
    s = sort_taxonomy([tvk], uksi_path).get(tvk) or {}
    return {
        "taxon_rank": g.get("taxon_rank"),
        "kingdom": g.get("kingdom"),
        "taxon_group": g.get("taxon_group"),
        "order_name": g.get("order_name"),
        "family": g.get("family"),
        "superfamily": g.get("superfamily"),
        "subfamily": s.get("subfamily") or None,
        "taxonomic_sort_key": g.get("taxonomic_sort_key"),
        "common_name": _uksi_common_name(tvk, uksi_path),
    }


def _uksi_common_name(tvk, uksi_path=None):
    """The taxon's common name by the suite's one rule (shared/common_name_pick.py), or None."""
    import paths
    from shared.common_name_pick import order_by_sql
    from shared.db_open import connect_ro
    conn = connect_ro(uksi_path or paths.UKSI_DB)
    try:
        row = conn.execute("SELECT cn.common_name FROM common_names cn WHERE cn.tvk = ? "
                           f"ORDER BY {order_by_sql()} LIMIT 1", (tvk,)).fetchone()
    except Exception:
        return None                   # no common_names table: no common name
    finally:
        conn.close()
    return (row[0] if row else None) or None


def with_redet_taxonomy(updates: Dict, old_tvk, uksi_path=None) -> Dict:
    """`updates` plus the taxonomy fields for the new TVK when the species TVK changed."""
    new_tvk = (updates.get('species_tvk') or "").strip()
    if new_tvk and new_tvk != (old_tvk or "").strip():
        updates.update(redet_taxonomy_fields(new_tvk, uksi_path))
    return updates


class ObservationDetailMixin:
    """Mixin providing record detail and navigation functionality."""

    def _on_row_double_clicked(self, index):
        """Handle row double-click to show record detail."""
        # Map from proxy to source
        source_index = self.sort_proxy.mapToSource(index)
        record = self.table_model.get_observation_at_row(source_index.row())
        if not record:
            return
        cols = self.table_model.get_columns()
        if (0 <= index.column() < len(cols) and cols[index.column()][0] == 'photos'
                and self.table_model.photo_count(record)):
            self._open_record_photos(record)          # the camera column: straight to the photos
            return
        self._show_record_detail(record)

    def _open_record_photos(self, record: Dict):
        """The camera column was double-clicked: the record's Photos window (14 Oct 2026)."""
        from ..dialogs.photos_window import PhotosWindow
        from shared import photo_links
        from shared.db_open import connect_ro
        from ...models.database import get_database
        value = (lambda k: record.get(k) if isinstance(record, dict) else getattr(record, k, None))
        rid = value('id')
        path = str(getattr(get_database(), 'main_db_path', '') or '')
        conn = connect_ro(path)
        try:
            mine = photo_links.photos_for_observation(conn, rid)
        finally:
            conn.close()
        self._photos_window = PhotosWindow(value('species_name') or '', mine, parent=self,
                                           record_kind='observation', record_id=rid,
                                           db_path=path or None)
        self._photos_window.show()

    def _show_record_detail(self, record: Dict):
        """Show the observation detail dialog."""
        from ..dialogs import RecordDetailDialog
        from ...models.database import get_database

        # Get species count for this species
        species_name = record.get('species_name', '')
        species_tvk = record.get('species_tvk', '')
        species_count = 0

        if species_tvk or species_name:
            try:
                if self._obs_repo and hasattr(self._obs_repo, 'count_by_species'):
                    species_count = self._obs_repo.count_by_species(species_tvk or species_name)
                else:
                    # Fallback query
                    db = get_database()
                    if species_tvk:
                        result = db.execute_main(
                            "SELECT COUNT(*) FROM observations WHERE species_tvk = ?",
                            (species_tvk,)
                        )
                    else:
                        result = db.execute_main(
                            "SELECT COUNT(*) FROM observations WHERE species_name = ?",
                            (species_name,)
                        )
                    species_count = result[0][0] if result else 0
            except Exception as e:
                print(f"[ObservationTab] Error counting species: {e}")

        # Get profile text if available
        profile_text = self._load_species_profile(species_tvk, species_name)

        dialog = RecordDetailDialog(
            record=record,
            species_count=species_count,
            record_type='observation',
            parent=self,
            uksi_model=self._uksi_model,
            profile_text=profile_text
        )

        # Store reference to track dialog
        self._current_detail_dialog = dialog

        # Connect signals for actions
        dialog.edit_requested.connect(self._on_detail_edit_requested)
        dialog.delete_requested.connect(self._on_detail_delete_requested)
        dialog.hide_requested.connect(self._on_detail_hide_requested)
        dialog.profile_requested.connect(self._on_profile_requested)
        dialog.navigate_to_observations.connect(self._on_navigate_to_observations)
        dialog.navigate_to_collection.connect(self._on_navigate_to_collection)

        dialog.exec()
        self._current_detail_dialog = None

    def _load_species_profile(self, species_tvk: str, species_name: str) -> str:
        """Profile text for display -- via the one shared reader."""
        try:
            from shared.species_accounts import get_preview_text
            return get_preview_text(species_tvk, species_name)
        except Exception as e:
            print(f"[ObservationTab] Error loading profile: {e}")
            return None

    def _on_detail_edit_requested(self, record: Dict):
        """Handle edit request from detail dialog."""
        # Close the detail dialog first
        if self._current_detail_dialog:
            self._current_detail_dialog.accept()

        from ..dialogs.edit_observation_dialog import EditObservationDialog
        from ...models.database import get_database

        uksi_model = getattr(self, '_uksi_model', None)
        vc_service = self._get_vc_service()

        dialog = EditObservationDialog(
            parent=self,
            uksi_model=uksi_model,
            vc_service=vc_service,
            observation=record,
            db=get_database()
        )
        if dialog.exec():
            obs_data = dialog.get_observation_data()
            record_id = record.get('id')
            if record_id:
                boundary_note, derived = "", {}
                conn = None
                try:
                    from shared.db_open import connect_rw
                    import paths
                    # A changed grid ref takes its VC and lat/long from the new reference,
                    # never the old ones (review OBS-03: SO539092 -> TQ5070 kept VC34)
                    derived, boundary_note = self._derive_location_fields(
                        obs_data.get('grid_ref'), record.get('grid_ref'), vc_service)
                    if not derived:
                        # Grid ref unchanged: leave its VC and lat/long as they are
                        for k in ('vice_county', 'vc_number'):
                            obs_data.pop(k, None)
                    conn = connect_rw(paths.OBSERVATUM_DB)
                    allowed = {'species_name', 'species_tvk', 'common_name', 'family',
                               'order_name', 'date', 'site_name', 'grid_ref',
                               'vice_county', 'vc_number', 'latitude', 'longitude',
                               'geodetic_datum', 'recorder', 'determiner', 'comment'}
                    # the sample fields send None for a blank: cleared = NULL (Round B)
                    # only fields that really changed are written (review 3 Dec 2026)
                    sample = {k: obs_data[k] for k in SAMPLE_FIELDS if k in obs_data
                              and obs_data[k] != record.get(k)}
                    updates = {k: v for k, v in obs_data.items() if k in allowed and v is not None}
                    # a text field cleared by hand is stored as NULL, not '' (deep dive 2 Dec)
                    updates = {k: (None if isinstance(v, str) and not v.strip()
                                   and k in CLEARABLE else v) for k, v in updates.items()}
                    updates.update(sample)
                    # Reference: only when the column exists; cleared = NULL (None is kept here)
                    reference_edit = ({'data_reference': obs_data['data_reference']}
                                      if 'data_reference' in obs_data else {})
                    updates.update(reference_edit)
                    updates.update(derived)         # may set NULLs: a VC that no longer applies
                    old_species = ""
                    if updates:
                        row = conn.execute("SELECT species_name, species_tvk FROM observations "
                                           "WHERE id = ?", (record_id,)).fetchone()
                        old_species = (row[0] if row else "") or ""
                        # a changed species brings its rank, kingdom, group, superfamily,
                        # subfamily and sort key with it (same code as the importers)
                        with_redet_taxonomy(updates, row[1] if row else None)
                        set_parts = [f"{k} = ?" for k in updates]
                        values = list(updates.values()) + [record_id]
                        conn.execute(
                            f"UPDATE observations SET {', '.join(set_parts)} WHERE id = ?",
                            values
                        )
                        # an edit made here: the next iRecord sync will not quietly undo it (A2).
                        # Only a real change counts (saving unchanged is not an edit).
                        from shared.sync_conflicts import differing, mark_edited, cleared
                        # the Reference is local only: changing it is not an edit for the sync
                        synced = {k: v for k, v in updates.items() if k != 'data_reference'}
                        if differing(dict(record), synced) or cleared(dict(record), synced):
                            mark_edited(conn, [record_id])
                        conn.commit()
                    # A re-determination: the record's linked photos follow (photos B5)
                    if old_species and updates.get('species_name') \
                            and updates['species_name'] != old_species:
                        # its linked specimens: asked, and updated first so their photos follow too (F129)
                        from .specimen_redet_prompt import offer
                        new_det = updates.get('determiner')
                        offer(self, conn, record_id, updates['species_name'],
                              bool(new_det) and new_det != record.get('determiner'))
                        from shared.photo_files import follow_redet
                        follow_redet(str(paths.OBSERVATUM_DB), "observation", record_id,
                                     old_species, updates['species_name'])
                    # its photos still in _Bench are filed once it has a species from UKSI
                    from shared.bench_photos import file_record_photos_at
                    file_record_photos_at(paths.OBSERVATUM_DB, "observation", [record_id])
                    self._load_data()
                    self.records_changed.emit()
                except Exception as e:
                    print(f"[ObservationTab] Error updating record: {e}")
                    from PySide6.QtWidgets import QMessageBox
                    QMessageBox.warning(self, "Edit not saved",
                                        f"The record could not be saved:\n\n{e}")
                finally:
                    if conn is not None:
                        try:
                            conn.rollback()      # nothing half-written; a no-op after a commit
                        except Exception:
                            pass
                        conn.close()
                if boundary_note:
                    from PySide6.QtWidgets import QMessageBox
                    if derived.get('vc_number'):
                        boundary_note += (
                            f"\n\nThe record has been given VC{derived['vc_number']} "
                            f"{derived.get('vice_county') or ''}. "
                            "Check this is right for where it was found.")
                    QMessageBox.information(self, "Vice-county", boundary_note)

    def _get_vc_service(self):
        """The tab's VC lookup, made on first use (it was never set, so edits kept the old VC)."""
        svc = getattr(self, '_vc_service', None)
        if svc is None:
            try:
                from ...services.vc_lookup_service import VCLookupService
                svc = VCLookupService()
            except Exception as e:
                print(f"[ObservationTab] VC lookup unavailable: {e}")
                svc = None
            self._vc_service = svc
        return svc

    @staticmethod
    def _derive_location_fields(new_ref, old_ref, vc_service):
        """Fields that follow from a changed grid ref, and any boundary note.

        Returns ({}, "") when the reference is unchanged. Otherwise vice_county /
        vc_number from VCLookupService.assess() and latitude / longitude (centre of
        the square, WGS84) from shared.osgb -- the same as Data Entry's commit. A
        reference with no VC (or an unreadable one) clears the old values rather than
        leaving them on the record; so does a grid reference emptied altogether (its latitude and longitude too).
        """
        def norm(r):
            return (r or "").upper().replace(" ", "")
        if not new_ref:
            # a grid reference emptied: the vice-county and the lat/long it gave go too
            # (empty -> NULL, R17 B7; latitude and longitude R18 B7)
            return ({'vice_county': None, 'vc_number': None,
                     'latitude': None, 'longitude': None} if norm(old_ref) else {}), ""
        if norm(new_ref) == norm(old_ref):
            return {}, ""
        from shared.osgb import gridref_to_wgs84
        out = {}
        ll = gridref_to_wgs84(norm(new_ref))
        if ll:
            out['latitude'], out['longitude'] = ll
            out['geodetic_datum'] = 'WGS84'
        else:
            out['latitude'] = out['longitude'] = None    # unreadable: not the old position
        if vc_service is None:
            return out, ("The vice-county lookup is not available, so the vice-county "
                         "was not updated for the new grid reference.")
        try:
            a = vc_service.assess(norm(new_ref))
        except Exception as e:
            print(f"[ObservationTab] VC assess failed for {new_ref}: {e}")
            return out, ("The vice-county could not be worked out for the new grid "
                         f"reference ({e}), so it was not updated.")
        if a:
            out['vice_county'] = a.get('vc_name')
            out['vc_number'] = a.get('vc_number')
            return out, a.get('note') or ""
        out['vice_county'] = None      # no VC (sea, or not readable): don't keep the old one
        out['vc_number'] = None
        return out, ""

    def _on_detail_delete_requested(self, record: Dict):
        """Handle delete request from detail dialog (already confirmed there).

        observatum.db is backed up first, as every delete is (OBS-04).

        A record that is also in iRecord is never deleted here, whoever asked (F72): it
        gets the "Also in iRecord" box and, at most, is hidden (review 13 Oct 2026).
        """
        from ..components import irecord_delete
        from ..components.delete_guard import backup_before_delete
        record_id = record.get('id')
        if irecord_delete.with_irecord([record]):
            choice = irecord_delete.ask(self, 1)
            if choice == irecord_delete.OPEN:
                irecord_delete.open_pages([record])
            elif choice == irecord_delete.HIDE:
                self._on_detail_hide_requested(record)
            return
        if not record_id:
            return
        from ..components import record_photos_delete
        from ...models.database import get_database
        db_path = str(getattr(get_database(), 'main_db_path', '') or '')
        from ..components import specimen_unlink_ask
        unlink = specimen_unlink_ask.ask(self, db_path, [record_id], "Delete Observation")
        if unlink is None:
            return                          # specimens are linked and he cancelled
        after = record_photos_delete.ask(self, db_path, [record_id], "Delete Observation")
        if after is None:
            return
        if backup_before_delete(self, "Delete Observation"):
            try:
                if unlink:                  # unlink and delete in one transaction
                    from shared.observation_delete import delete_observations
                    delete_observations(get_database(), [record_id], unlink=True)
                elif self._obs_repo:
                    self._obs_repo.delete(record_id)
                elif self._observation_model:
                    self._observation_model.delete(record_id)
                after()
                self._load_data()
                self.records_changed.emit()
            except Exception as e:
                print(f"[ObservationTab] Error deleting record: {e}")
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "Delete Observation",
                                    f"The record could not be deleted:\n\n{e}")

    def _on_detail_hide_requested(self, record: Dict):
        """"Deleted in iRecord -- remove here" (F72): hide the record, never delete it.

        observatum.db is backed up first, as every delete is; the iRecord ID is remembered
        so the next download cannot bring the record back (shared/hidden_records.py).
        """
        from ..components.irecord_delete import hide_records
        try:
            if hide_records(self, [record], title="Remove here"):
                self._load_data()
                self.records_changed.emit()
        except Exception as e:
            print(f"[ObservationTab] Error hiding record: {e}")
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Remove here",
                                f"The record could not be hidden:\n\n{e}")

    def _on_profile_requested(self, record: Dict):
        """Handle profile view/create request from detail dialog."""
        from ..home.species_profile_dialog import SpeciesProfileDialog
        
        species_data = {
            'scientific_name': record.get('species_name') or record.get('species'),
            'species_name': record.get('species_name') or record.get('species'),
            'tvk': record.get('species_tvk') or record.get('tvk'),
            'common_name': record.get('common_name') or record.get('common'),
        }
        
        profile_dialog = SpeciesProfileDialog(species_data, self)
        
        # Connect with lambda to capture detail dialog reference
        detail_dialog = getattr(self, '_current_detail_dialog', None)
        if detail_dialog and hasattr(detail_dialog, 'update_profile'):
            profile_dialog.profile_saved.connect(lambda text: detail_dialog.update_profile(text))
        
        profile_dialog.exec()

    def _on_navigate_to_observations(self, species_name: str):
        """Handle navigation within Observation tab - apply species filter."""
        # This species alone: no filter left over from before (OBS-08)
        self.show_species(species_name)

    def _on_navigate_to_collection(self, species_name: str):
        """Handle navigation to Insect Collection tab."""
        self.navigate_to_collection.emit(species_name)
