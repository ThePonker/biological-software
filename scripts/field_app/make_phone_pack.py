"""make_phone_pack -- build the field app's phone pack from Wil's databases (READ ONLY), 30 Nov 2026.

The phone pack is the one file that carries private or licensed data to the phone: the UKSI
species list, the suite's controlled lists, recorder / determiner names, open Commercial jobs and
recent sites. It is never put on the web (the app's public address holds only the app itself).

    py -3.14 scripts\\field_app\\make_phone_pack.py            dry run: counts and sizes only
    py -3.14 scripts\\field_app\\make_phone_pack.py --write    write the pack

Reads (read-only, mode=ro): data\\uksi.db, data\\observatum.db, shared\\vocab.py and Observatum's
constants (parsed as text, nothing imported). Writes one new file, never overwriting:
    %USERPROFILE%\\OneDrive\\Field app\\phone_pack_<yyyymmdd-hhmm>.zip   (or --out <folder>)
Nothing in the suite's databases is changed.

Pack contents (format "flauna-phone-pack", version 1):
  manifest.json  what is in the pack and where it came from
  species.json   taxa [tvk, name, label, rank, order, family], synonyms [name, taxon index],
                 common names [name, taxon index, preferred]
  lists.json     sex, stage, method (shared/vocab.py), certainty (Observatum constants)
  people.json    recorder and determiner names in use, most used first
  jobs.json      open Commercial jobs: name, project, client, embargo date
  sites.json     sites recorded in the last 3 years with their most used grid ref
  used.json      [tvk, number of records] for every species in Wil's records, so the species
                 he records come first in the search
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import sqlite3
import sys
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORMAT, FORMAT_VERSION = "flauna-phone-pack", 1


def ro(path: Path) -> sqlite3.Connection:
    if not path.exists():
        sys.exit(f"Not found: {path}")
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def literal_lists(path: Path, names) -> dict:
    """Read list constants from a .py file as text (ast), without importing it."""
    out = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in names:
                out[node.targets[0].id] = [v for v in ast.literal_eval(node.value) if v]
    missing = [n for n in names if n not in out]
    if missing:
        sys.exit(f"{path.name}: could not read {', '.join(missing)}")
    return out


def species(conn) -> dict:
    taxa, pos = [], {}
    for tvk, name, rank, order, family in conn.execute(
            'SELECT tvk, scientific_name, rank, "order", family FROM taxa ORDER BY sort_code, scientific_name'):
        pos[tvk] = len(taxa)
        taxa.append([tvk, name, "", rank or "", order or "", family or ""])
    try:
        for tvk, label in conn.execute("SELECT tvk, label FROM taxon_qualifiers WHERE COALESCE(qualifier,'') != ''"):
            if tvk in pos and label:
                taxa[pos[tvk]][2] = label
    except sqlite3.Error:
        pass
    syn = [[s, pos[t]] for s, t in conn.execute("SELECT synonym, tvk FROM synonyms") if t in pos]
    com = [[c, pos[t], int(p or 0)] for c, t, p in
           conn.execute("SELECT common_name, tvk, preferred FROM common_names") if t in pos]
    return {"taxa": taxa, "synonyms": syn, "common": com}


def people(conn) -> dict:
    def names(col):
        cnt = Counter()
        for (v,) in conn.execute(f"SELECT {col} FROM observations WHERE COALESCE({col},'') != ''"):
            cnt[" ".join(str(v).split())] += 1
        return [n for n, k in cnt.most_common(60) if k >= 3]
    return {"recorders": names("recorder"), "determiners": names("determiner")}


def jobs(conn) -> list:
    rows = conn.execute("SELECT name, project, client, embargo_until FROM entry_jobs "
                        "WHERE mode = 'Commercial' AND status = 'active' ORDER BY name").fetchall()
    return [{"name": n, "project_name": p or "", "client": c or "", "embargo_until": e or ""}
            for n, p, c, e in rows]


def sites(conn) -> list:
    since = (date.today() - timedelta(days=3 * 365)).isoformat()
    refs: dict = {}
    for site, gr in conn.execute("SELECT site_name, grid_ref FROM observations WHERE date >= ? "
                                 "AND COALESCE(site_name,'') != '' AND COALESCE(grid_ref,'') != ''", (since,)):
        site = " ".join(str(site).split())
        gr = str(gr).replace(" ", "").upper()
        refs.setdefault(site, Counter())[gr[:6] if len(gr) >= 6 else gr] += 1
    return [{"site_name": s, "grid_ref": c.most_common(1)[0][0]} for s, c in sorted(refs.items())]


def used(conn) -> list:
    return [[t, n] for t, n in conn.execute(
        "SELECT species_tvk, COUNT(*) FROM observations WHERE COALESCE(species_tvk,'') != '' "
        "GROUP BY species_tvk ORDER BY COUNT(*) DESC")]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true", help="write the pack (default: dry run)")
    ap.add_argument("--out", type=Path, default=Path(os.environ.get("USERPROFILE", str(Path.home())))
                    / "OneDrive" / "Field app")
    a = ap.parse_args()

    uksi, obs = ro(ROOT / "data" / "uksi.db"), ro(ROOT / "data" / "observatum.db")
    vocab = literal_lists(ROOT / "shared" / "vocab.py", ("SEX_OPTIONS", "STAGE_OPTIONS", "SAMPLE_METHOD_OPTIONS"))
    const = literal_lists(ROOT / "Observatum" / "src" / "utils" / "constants.py", ("CERTAINTY_OPTIONS",))
    parts = {
        "species.json": species(uksi),
        "lists.json": {"sex": vocab["SEX_OPTIONS"], "stage": vocab["STAGE_OPTIONS"],
                       "method": vocab["SAMPLE_METHOD_OPTIONS"], "certainty": const["CERTAINTY_OPTIONS"]},
        "people.json": people(obs),
        "jobs.json": jobs(obs),
        "sites.json": sites(obs),
        "used.json": used(obs),
    }
    uksi.close()
    obs.close()
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    manifest = {"format": FORMAT, "format_version": FORMAT_VERSION, "made": datetime.now().isoformat(timespec="seconds"),
                "uksi_db_date": datetime.fromtimestamp((ROOT / "data" / "uksi.db").stat().st_mtime).date().isoformat(),
                "counts": {"taxa": len(parts["species.json"]["taxa"]), "synonyms": len(parts["species.json"]["synonyms"]),
                           "common_names": len(parts["species.json"]["common"]),
                           "recorders": len(parts["people.json"]["recorders"]),
                           "determiners": len(parts["people.json"]["determiners"]),
                           "jobs": len(parts["jobs.json"]), "sites": len(parts["sites.json"]),
                           "species_recorded": len(parts["used.json"]),
                           "methods": len(parts["lists.json"]["method"])}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for name, data in parts.items():
            z.writestr(name, json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps(manifest["counts"], indent=2))
    print("Open jobs:", ", ".join(f"{j['name']} ({j['project_name']} / {j['client']})" for j in parts["jobs.json"]) or "none")
    print(f"Pack size: {len(buf.getvalue()) / 1e6:.1f} MB")
    target = a.out / f"phone_pack_{stamp}.zip"
    if not a.write:
        print(f"DRY RUN -- nothing written. With --write it would write: {target}")
        print("Nothing has been changed.")
        return
    a.out.mkdir(parents=True, exist_ok=True)
    if target.exists():
        sys.exit(f"Already exists, not overwritten: {target}")
    target.write_bytes(buf.getvalue())
    print(f"Written: {target}")
    print("The suite's databases were only read. Nothing in them has been changed.")


if __name__ == "__main__":
    main()
