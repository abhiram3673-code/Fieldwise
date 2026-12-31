import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import app
from engine import Profile, crops
from references import build, catalog
from soil import bounds, step


class ReferenceTests(unittest.TestCase):
    def test_published_limits_and_trigger(self):
        for name, pair in {"Loam": (27, 12), "Sandy loam": (20, 8), "Clay loam": (32, 14)}.items():
            self.assertEqual(bounds(name, "Tomato")[:2], pair)
        self.assertAlmostEqual(bounds("Clay loam", "Tomato")[2], 24.8)
        self.assertAlmostEqual(bounds("Loam", "Maize")[2], 18.75)

    def test_catalog_matches_engine(self):
        data = app.references()
        self.assertEqual(set(data["crops"]), {"Tomato", "Maize", "Wheat"})
        for name, row in data["crops"].items():
            self.assertEqual(crops[name][2], [row["kc_initial"], row["kc_mid"], row["kc_end"]])
            self.assertEqual(crops[name][3], row["depletion"])
            self.assertEqual(row["kc_source"], "kc")
            self.assertEqual(row["root_source"], "roots")
        for row in data["soils"].values():
            self.assertEqual(row["source"], "water")

    def test_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            db = sqlite3.connect(Path(tmp) / "fieldwise-reference.sqlite")
            try:
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE soil_parameters SET wp=fc")
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE crop_parameters SET depletion=2")
            finally:
                db.close()

    def test_legacy_profile_without_revision(self):
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        try:
            db.execute("CREATE TABLE fields (id INTEGER, profile TEXT, start TEXT)")
            data = Profile(soil="Clay loam", setup="Measured", initial=33).model_dump(mode="json")
            del data["revision"]
            db.execute("INSERT INTO fields VALUES(1,?,?)", (json.dumps(data), app.clock().isoformat()))
            _, p, _ = app.state(db, 1)
            self.assertEqual(p.revision, "legacy")
            self.assertEqual(bounds(p.soil, p.crop, p.revision), (34, 19, 28))
            self.assertEqual(catalog(p.revision)["soils"]["Sandy loam"]["fc"], 21)
        finally:
            db.close()

    def test_legacy_step(self):
        args = ([33]*3, "Clay loam", "Tomato", 45, 45, 0, 0, 0)
        self.assertEqual(step(*args, "legacy")[2], 0)
        self.assertGreater(step(*args)[2], 0)

    def test_reject_new_legacy_and_over_capacity(self):
        for profile in [Profile(revision="legacy"), Profile(soil="Clay loam", setup="Measured", initial=33)]:
            with self.assertRaises(app.HTTPException) as err:
                app.create(profile)
            self.assertEqual(err.exception.status_code, 400)
