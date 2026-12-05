"""make_map_pack -- cut offline map packs for the field app from OS Open Zoomstack (READ ONLY), 30 Nov 2026.

The source is the OS Open Zoomstack Vector Tiles file (.mbtiles, ~2.85 GB, Open Government Licence).
It is only read. Each pack is a new PMTiles file written next to it; nothing is ever overwritten.

    py -3.14 scripts\\field_app\\make_map_pack.py info
        zoom levels, tiles and sizes in the source
    py -3.14 scripts\\field_app\\make_map_pack.py gb --maxzoom 9
        the whole of GB at low zoom (dry run: tile count and size; add --write to write it)
    py -3.14 scripts\\field_app\\make_map_pack.py area --name Hook --centre SU7453 --km 6 --write
        one job area at field zoom: a square of --km a side round a grid ref
        (or --corners SU7050 SU7856 for a box given by two grid refs)

Needs:  py -3.14 -m pip install pmtiles      (Protomaps' own library, BSD licence)
Source: --source, default %USERPROFILE%\\OS data\\OS_Open_Zoomstack\\Map_Packs\\OS_Open_Zoomstack.mbtiles
Output: the source's folder, e.g. Zoomstack_GB_z0-9.pmtiles, Zoomstack_Hook_z10-16.pmtiles
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared import osgb  # noqa: E402  (the suite's grid ref code: import, don't copy)

DEFAULT_SOURCE = (Path(os.environ.get("USERPROFILE", str(Path.home()))) / "OS data" / "OS_Open_Zoomstack"
                  / "Map_Packs" / "OS_Open_Zoomstack.mbtiles")
ATTRIBUTION = "Contains OS data © Crown copyright and database right " + str(date.today().year)


def open_ro(path: Path) -> sqlite3.Connection:
    if not path.exists():
        sys.exit(f"Source not found: {path}")
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def metadata(conn) -> dict:
    return {k: v for k, v in conn.execute("SELECT name, value FROM metadata")}


def zoom_range(conn):
    lo, hi = conn.execute("SELECT MIN(zoom_level), MAX(zoom_level) FROM tiles").fetchone()
    return int(lo), int(hi)


def lonlat_to_tile(lon, lat, z):
    n = 1 << z
    x = int((lon + 180.0) / 360.0 * n)
    lat_r = math.radians(max(min(lat, 85.0511), -85.0511))
    y = int((1.0 - math.asinh(math.tan(lat_r)) / math.pi) / 2.0 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def gridref_lonlat(ref: str):
    got = osgb.gridref_to_en(ref)
    if not got:
        sys.exit(f"Not a grid ref I can read: {ref}")
    e, n, size = got
    lat, lon = osgb.osgb_en_to_wgs84(e + size / 2, n + size / 2)
    return lon, lat, e, n, size


def box_from_args(a):
    """(west, south, east, north) in WGS84 degrees."""
    if a.corners:
        pts = []
        for ref in a.corners:
            got = osgb.gridref_to_en(ref)
            if not got:
                sys.exit(f"Not a grid ref I can read: {ref}")
            e, n, size = got
            pts += [(e, n), (e + size, n + size)]
        es, ns = [p[0] for p in pts], [p[1] for p in pts]
        e0, e1, n0, n1 = min(es), max(es), min(ns), max(ns)
    else:
        _, _, e, n, size = gridref_lonlat(a.centre)
        half = a.km * 500.0
        cx, cy = e + size / 2, n + size / 2
        e0, e1, n0, n1 = cx - half, cx + half, cy - half, cy + half
    corners = [osgb.osgb_en_to_wgs84(x, y) for x in (e0, e1) for y in (n0, n1)]
    lats, lons = [c[0] for c in corners], [c[1] for c in corners]
    return min(lons), min(lats), max(lons), max(lats)


def tile_query(conn, z, box):
    """Yield (z, x, y_xyz, data) for zoom z, inside box (or all of z when box is None)."""
    if box is None:
        rows = conn.execute("SELECT tile_column, tile_row, tile_data FROM tiles WHERE zoom_level = ?", (z,))
    else:
        w, s, e, n = box
        x0, y0 = lonlat_to_tile(w, n, z)          # XYZ: north is the smaller y
        x1, y1 = lonlat_to_tile(e, s, z)
        flip = (1 << z) - 1
        rows = conn.execute("SELECT tile_column, tile_row, tile_data FROM tiles WHERE zoom_level = ? "
                            "AND tile_column BETWEEN ? AND ? AND tile_row BETWEEN ? AND ?",
                            (z, x0, x1, flip - y1, flip - y0))
    for x, tms_y, data in rows:
        yield z, x, (1 << z) - 1 - tms_y, data


def survey(conn, zooms, box):
    count = size = 0
    for z in zooms:
        for _, _, _, data in tile_query(conn, z, box):
            count += 1
            size += len(data)
    return count, size


def write_pack(conn, meta, zooms, box, target: Path):
    import gzip

    from pmtiles.convert import mbtiles_to_header_json
    from pmtiles.tile import zxy_to_tileid
    from pmtiles.writer import write

    # Only the tile positions are held in memory (not the tile data), so all of GB at
    # full detail (about 2.8 GB) can be written on an ordinary PC. Each tile is then read
    # back from the read-only .mbtiles in the order the PMTiles writer needs.
    ids = []
    for z in zooms:
        for z_, x, y, _data in tile_query(conn, z, box):
            ids.append((zxy_to_tileid(z_, x, y), z_, x, (1 << z_) - 1 - y))
    ids.sort(key=lambda t: t[0])
    is_pbf = meta.get("format") == "pbf"

    def tiles_in_order():
        for tid, z_, x, tms_y in ids:
            row = conn.execute("SELECT tile_data FROM tiles WHERE zoom_level = ? AND tile_column = ? "
                               "AND tile_row = ?", (z_, x, tms_y)).fetchone()
            yield tid, row[0]

    tiles = ids
    with write(str(target)) as writer:
        for tid, data in tiles_in_order():
            if is_pbf and data[:2] != b"\x1f\x8b":
                data = gzip.compress(data, mtime=0)
            writer.write_tile(tid, data)
        header, pm_meta = mbtiles_to_header_json(dict(meta))
        header["min_zoom"], header["max_zoom"] = min(zooms), max(zooms)
        if box is not None:
            w, s, e, n = box
            header["min_lon_e7"], header["min_lat_e7"] = int(w * 1e7), int(s * 1e7)
            header["max_lon_e7"], header["max_lat_e7"] = int(e * 1e7), int(n * 1e7)
            header["center_lon_e7"], header["center_lat_e7"] = int((w + e) / 2 * 1e7), int((s + n) / 2 * 1e7)
        header["center_zoom"] = min(zooms)
        pm_meta["attribution"] = ATTRIBUTION
        pm_meta["flauna_pack"] = {"made": date.today().isoformat(), "zooms": [min(zooms), max(zooms)],
                                  "box_wgs84": list(box) if box else None, "source": "OS Open Zoomstack"}
        writer.finalize(header, pm_meta)
    return len(tiles)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="zoom levels, tiles and sizes in the source")
    g = sub.add_parser("gb", help="all of GB at low zoom")
    g.add_argument("--maxzoom", type=int, required=True)
    g.add_argument("--write", action="store_true")
    r = sub.add_parser("area", help="one job area at field zoom")
    r.add_argument("--name", required=True, help="short name for the file, e.g. Hook")
    r.add_argument("--centre", help="grid ref at the middle of the area")
    r.add_argument("--km", type=float, default=6.0, help="side of the square in km (default 6)")
    r.add_argument("--corners", nargs=2, metavar="GRIDREF", help="two grid refs at opposite corners")
    r.add_argument("--minzoom", type=int, help="first zoom (default: the GB pack's max + 1, i.e. 10)", default=10)
    r.add_argument("--write", action="store_true")
    a = ap.parse_args()

    conn = open_ro(a.source)
    meta = metadata(conn)
    lo, hi = zoom_range(conn)

    if a.cmd == "info":
        print(f"Source: {a.source}  ({a.source.stat().st_size / 1e9:.2f} GB)")
        for k in ("name", "format", "minzoom", "maxzoom", "bounds", "attribution", "version"):
            if k in meta:
                print(f"  {k}: {meta[k][:200]}")
        layers = json.loads(meta.get("json", "{}")).get("vector_layers", [])
        print("  layers:", ", ".join(sorted(v["id"] for v in layers)))
        print(" zoom    tiles      MB")
        for z, n, b in conn.execute("SELECT zoom_level, COUNT(*), SUM(LENGTH(tile_data)) FROM tiles "
                                    "GROUP BY zoom_level ORDER BY zoom_level"):
            print(f"  {z:>3} {n:>8} {b / 1e6:>7.1f}")
        print("READ ONLY. Nothing has been changed.")
        return

    if a.cmd == "gb":
        zooms, box = list(range(lo, min(a.maxzoom, hi) + 1)), None
        target = a.source.parent / f"Zoomstack_GB_z{zooms[0]}-{zooms[-1]}.pmtiles"
    else:
        if not (a.centre or a.corners):
            sys.exit("Give --centre GRIDREF (with --km) or --corners GRIDREF GRIDREF")
        zooms, box = list(range(max(a.minzoom, lo), hi + 1)), box_from_args(a)
        safe = "".join(ch for ch in a.name if ch.isalnum() or ch in "-_") or "area"
        target = a.source.parent / f"Zoomstack_{safe}_z{zooms[0]}-{zooms[-1]}.pmtiles"
        print(f"Box (WGS84): W {box[0]:.4f}  S {box[1]:.4f}  E {box[2]:.4f}  N {box[3]:.4f}")

    count, size = survey(conn, zooms, box)
    print(f"Zooms {zooms[0]}-{zooms[-1]}: {count} tiles, about {size / 1e6:.1f} MB")
    if not a.write:
        print(f"DRY RUN -- nothing written. With --write it would write: {target}")
        print("Nothing has been changed.")
        return
    if target.exists():
        sys.exit(f"Already exists, not overwritten: {target}")
    try:
        import pmtiles  # noqa: F401
    except ImportError:
        sys.exit("Needs the pmtiles library first:  py -3.14 -m pip install pmtiles")
    n = write_pack(conn, meta, zooms, box, target)
    print(f"Written: {target}  ({n} tiles, {target.stat().st_size / 1e6:.1f} MB)")
    print("The Zoomstack file was only read. Nothing else has been changed.")


if __name__ == "__main__":
    main()
