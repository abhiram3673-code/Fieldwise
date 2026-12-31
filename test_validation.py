import json
import math
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

import validation as v
from fastapi.testclient import TestClient
import app


class ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = v.evaluate()

    def test_metrics(self):
        m = v.metrics([10,20],[12,16])
        self.assertEqual(m["mae_pp"],3)
        self.assertAlmostEqual(m["rmse_pp"],math.sqrt(10))
        self.assertEqual(m["bias_pp"],-1)
        self.assertAlmostEqual(m["nse"],0.6)
        self.assertEqual(m["mape_percent"],20)
        self.assertIsNone(v.metrics([0],[1])["mape_percent"])
        self.assertIsNone(v.metrics([10],[11])["nse"])
        for args in [([],[]),([1],[1,2]),([1],[float("nan")])]:
            with self.assertRaises(ValueError):
                v.metrics(*args)

    def test_depth_mapping(self):
        self.assertEqual(v.layer_means([15,45,75],[10,20,30],75),[10,18,26])
        with self.assertRaises(ValueError):
            v.layer_means([15,15],[10,20],30)

    def test_real_inputs_and_no_interpolation_of_targets(self):
        r = self.report
        self.assertEqual(r["observation_count"],34)
        self.assertEqual(r["metrics"]["n"],33)
        self.assertEqual(r["baseline_metrics"]["n"],33)
        self.assertEqual(r["initialization_date"],"2023-06-05")
        self.assertEqual(r["end_date"],"2023-10-27")
        self.assertFalse(r["series"][0]["scored"])
        self.assertTrue(any(p["observed_vwc"] is None for p in r["series"]))
        self.assertTrue(all(not p["scored"] for p in r["series"] if p["observed_vwc"] is None))
        self.assertEqual(r, v.evaluate())

    def test_future_observation_never_changes_prediction(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for p in v.DATA.iterdir():
                shutil.copy(p,folder/p.name)
            p = folder/"E42FF2023.sws"
            text = p.read_text()
            # Alter a later target only in test fixture; never modify real data.
            line = next(x for x in text.splitlines() if x.startswith("2023-166"))
            changed = line.split()
            changed[9] = "0.999"
            p.write_text(text.replace(line," ".join(changed)))
            manifest = folder/"manifest.json"
            data = json.loads(manifest.read_text())
            with self.assertRaisesRegex(ValueError,"checksum mismatch"):
                v.evaluate(folder)
            data["sha256"][p.name] = v.digest(p.read_bytes())
            manifest.write_text(json.dumps(data))
            result = v.evaluate(folder)
            self.assertEqual([x["predicted_vwc"] for x in result["series"]],
                             [x["predicted_vwc"] for x in self.report["series"]])
            self.assertNotEqual(result["metrics"], self.report["metrics"])

    def test_missing_and_forecast_weather_rejected(self):
        inputs,_ = v.read_inputs()
        from datetime import date
        first = last = date(2023,5,2)
        text = inputs["LIRFWeather2023.wth"]
        line = next(x for x in text.splitlines() if x.startswith("2023-122"))
        for bad in [text.replace(line,""),text.replace(line,line[:-1]+"P")]:
            with self.assertRaises(ValueError):
                v.weather_rows(bad,first,last)

    def test_persistence_and_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"validation.sqlite"
            v.persist(self.report,db)
            v.persist(self.report,db)
            with sqlite3.connect(db) as con:
                rows = con.execute("select report from validation_runs").fetchall()
                self.assertEqual(len(rows),1)
                self.assertEqual(json.loads(rows[0][0]),self.report)
        with TestClient(app.app) as client:
            r = client.get("/api/validation")
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json(), self.report)
