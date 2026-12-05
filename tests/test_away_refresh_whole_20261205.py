# ruff: noqa: F811  (the `world` fixture is imported from test_away_mode, then used by name)
"""5 Dec 2026: the laptop refresh is all-or-nothing as a whole. The databases and the static
files are all staged first; a failure while staging a static file replaces nothing, so the
laptop keeps its earlier copy exactly as it was."""
import shutil
import sqlite3

import pytest
from test_away_mode import _refresh, world  # noqa: F401  (world is a fixture)

from scripts import make_away_copy as mac
from shared import away_mode


def _count(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    finally:
        c.close()


def test_a_static_file_failing_replaces_nothing(world, monkeypatch):
    dest, made1 = _refresh(world)
    c = sqlite3.connect(str(world["data"] / "observatum.db"))
    c.execute("INSERT INTO observations (species) VALUES ('later')")
    c.commit()
    c.close()
    (world["data"] / "saved_filters.json").write_text('{"new": 1}')
    mac.main([])                                            # a newer away copy is ready
    real = shutil.copy2

    def copy2(src, dst, *a, **k):
        if str(src).endswith("saved_filters.json"):
            raise OSError("disk full")
        return real(src, dst, *a, **k)
    monkeypatch.setattr(shutil, "copy2", copy2)
    with pytest.raises(OSError):
        away_mode.refresh_local_copy(root=world["root"], away=world["away"], dest=dest)
    assert _count(dest / "observatum.db") == 3              # the database was not replaced
    assert away_mode.read_manifest(dest)["made_at"] == made1
    assert (dest / "saved_filters.json").read_text() == "{}"
    monkeypatch.setattr(shutil, "copy2", real)              # next time it all goes in
    away_mode.refresh_local_copy(root=world["root"], away=world["away"], dest=dest)
    assert _count(dest / "observatum.db") == 4
    assert (dest / "saved_filters.json").read_text() == '{"new": 1}'
    assert not list(dest.rglob("*.tmp"))


def test_an_unchanged_copy_still_takes_new_static_files(world):
    dest, made1 = _refresh(world)
    (world["data"] / "maps" / "vc.geojson").write_text('{"v": 2}')
    made2 = away_mode.refresh_local_copy(root=world["root"], away=world["away"], dest=dest)
    assert made2 == made1
    assert (dest / "maps" / "vc.geojson").read_text() == '{"v": 2}'
