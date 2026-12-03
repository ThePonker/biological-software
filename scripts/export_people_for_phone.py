"""export_people_for_phone.py -- write the People list for the phone app. READ ONLY.

    py -3.14 scripts\\export_people_for_phone.py [--db PATH] [--out PATH]

Writes UTF-8 JSON, [{"standard": "Heeney, W.J.", "spellings": ["Heeney, Wil", ...]}, ...], sorted by
standard name, to data\\people_for_phone.json by default. observatum.db is opened read-only.
"""
import argparse
import json
import os
import sqlite3
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "Observatum")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import paths  # noqa: E402
from shared import people as pp  # noqa: E402

FINAL = "READ ONLY -- nothing in the database has been changed."


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=str(paths.OBSERVATUM_DB))
    ap.add_argument("--out", default=str(paths.DATA_DIR / "people_for_phone.json"))
    a = ap.parse_args(argv)
    conn = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    try:
        rows = pp.phone_pack_names(conn)
    finally:
        conn.close()
    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print(f"{len(rows):,} people written to {a.out}")
    print(FINAL)
    return 0


if __name__ == "__main__":
    sys.exit(main())
