#!/usr/bin/env python3
"""Restore the Inky Impression model after a LaraPaper device catalogue sync."""

import sqlite3
from contextlib import closing

DB_PATH = "/var/lib/docker/volumes/larapaper_database/_data/database.sqlite"
MODEL = "inky_impression_7_3"


def main():
    with closing(sqlite3.connect(f"file:{DB_PATH}?mode=rw", uri=True)) as db:
        palette = db.execute(
            "SELECT id FROM device_palettes WHERE name = 'color-spectra6'"
        ).fetchone()
        if palette is None:
            raise SystemExit("Spectra 6 palette missing from the LaraPaper catalogue")

        desired = (6, 3, palette[0])
        current = db.execute(
            "SELECT colors, bit_depth, palette_id FROM device_models WHERE name = ?",
            (MODEL,),
        ).fetchone()
        if current is None:
            raise SystemExit(f"Device model {MODEL} missing from the LaraPaper catalogue")
        if current != desired:
            db.execute(
                "UPDATE device_models SET colors = ?, bit_depth = ?, palette_id = ? WHERE name = ?",
                (*desired, MODEL),
            )
            db.commit()
    print(f"{MODEL}: 6 colours, 3-bit model, Spectra 6 palette {palette[0]}")


if __name__ == "__main__":
    main()
