"""Build a disposable SQLite catalog next to the application, outside field history."""
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
CURRENT = "v1"


def build(directory=ROOT):
    target = directory / "fieldwise-reference.sqlite"
    # Publish only a complete catalog. A failed build leaves the old file intact.
    with TemporaryDirectory(dir=directory) as tmp:
        path = Path(tmp) / target.name
        con = sqlite3.connect(path)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript((ROOT / "references.sql").read_text(encoding="utf-8"))

            def rows(table, key):
                return {r[key]: dict(r) for r in con.execute("SELECT * FROM " + table)}

            sources = rows("sources", "id")
            crops = rows("crop_parameters", "name")
            growth = rows("growth_assumptions", "crop")
            hydraulic = rows("soil_assumptions", "name")
            soils = {CURRENT: {}, "legacy": {}}
            for row in con.execute("SELECT * FROM soil_parameters"):
                if row["fc"] >= hydraulic[row["name"]]["saturation"]:
                    raise ValueError("Field capacity must be below saturation")
                soils[row["revision"]][row["name"]] = dict(row)
            if set(crops) != set(growth) or any(set(s) != set(hydraulic) for s in soils.values()):
                raise ValueError("Incomplete reference catalog")
        finally:
            con.close()
        os.replace(path, target)
    return sources, crops, growth, hydraulic, soils


SOURCES, CROPS, GROWTH, HYDRAULIC, SOILS = build()


def catalog(revision=CURRENT):
    return dict(revision=revision, sources=SOURCES, crops=CROPS, growth=GROWTH,
                soils=SOILS[revision], hydraulic=HYDRAULIC)
