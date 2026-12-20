import unittest, os, json, tempfile
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta
from engine import Profile, weather, advise, aligned, fields, hour, soils, step
import assistant


class Test(unittest.TestCase):
    n = datetime(2026, 12, 20, 10)

    def case(self, mode="Dry demo", initial=22.7, setup="Measured", **kw):
        p = Profile(
            mode=mode,
            setup=setup,
            sown=self.n.date() - timedelta(days=45),
            initial=initial,
            **kw
        )
        d = advise(p, self.n, self.n, {}, weather(p, self.n, self.n))
        d["logs"] = []
        return d

    def test_demos(self):
        a = self.case()
        b = self.case("Rain demo")
        self.assertGreater(a["depth"], 0)
        self.assertEqual(b["depth"], 0)
        self.assertFalse(b["urgent"])
        self.assertEqual(sum(len(g["scenarios"]) for g in b["groups"]), 12)
        self.assertEqual([r["total"] for r in b["scenarios"]], [16, 8, 16, 0])
        self.assertGreaterEqual(
            min(b["groups"][0]["scenarios"][3]["planned"][1:13]), b["trigger"]
        )

    def test_duration(self):
        a = self.case(flow=4000)
        self.assertGreater(a["minutes"], 60)
        self.assertAlmostEqual(a["minutes"] * 4000 / 60, a["litres"], delta=4)
        self.assertGreater(a["after"][2], a["after"][1])

    def test_rate_limit(self):
        self.assertTrue(self.case(flow=100000)["urgent"])

    def test_extreme(self):
        self.assertTrue(self.case(initial=5)["urgent"])

    def test_soil(self):
        for soil in soils:
            a, b, c, d = step([34, 35, 36], soil, "Tomato", 45, 34, 44, 6, 0.7)
            self.assertAlmostEqual(105 * 1.5 + 50, sum(a) * 1.5 + b + c + d)

    def test_alignment(self):
        h = {k: [1, 2, 3] for k in fields.split(",")}
        h["time"] = [(self.n + i * hour).isoformat() for i in range(3)]
        self.assertEqual(aligned(h)[self.n], [1, 1, 1, 2, 2])

    def test_automatic(self):
        self.assertGreater(
            self.case(setup="Automatic", observation="Moist")["initial"],
            self.case(setup="Automatic", observation="Dry")["initial"],
        )

    def test_ai(self):
        d = self.case()
        with patch.dict(os.environ, GEMINI_API_KEY="stub"), patch(
            "google.genai.Client"
        ) as client:
            result = (
                client.return_value.__enter__.return_value.interactions.create.return_value
            )
            result.output_text = '{"topic":"dry","reply":"{{fact}}"}'
            assistant.generate.cache_clear()
            a = assistant.explain_daily(d, "what if it stays dry?")
            self.assertIn("Gemini", a["mode"])
            self.assertIn(d["action"], a["text"])
            self.assertIn("No rain", a["text"])
            result.output_text = '{"topic":"plan","reply":"Apply 200 mm"}'
            b = assistant.explain_daily(d, "override")
            self.assertNotIn("200 mm", b["text"])
            self.assertIn("Local guide", b["mode"])
            self.assertNotIn(
                "latitude",
                str(
                    client.return_value.__enter__.return_value.interactions.create.call_args
                ),
            )
            assistant.generate.cache_clear()

    def test_local(self):
        with patch.dict(os.environ, GEMINI_API_KEY=""):
            a = self.case()
            self.assertIn(
                str(a["minutes"]), assistant.explain(a, "pump duration")["text"]
            )
            self.assertIn(
                "No rain", assistant.explain(a, "what if rain fails?")["text"]
            )

    def test_events(self):
        import app

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            app, "clock", return_value=self.n
        ):
            old = os.getcwd()
            try:
                os.chdir(tmp)
                with app.db() as c:
                    c.executescript(
                        "CREATE TABLE fields(id INTEGER PRIMARY KEY,profile TEXT,start TEXT); CREATE TABLE settings(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE events(id INTEGER PRIMARY KEY,field INTEGER,t TEXT,mm REAL,minutes INTEGER,method TEXT);CREATE TABLE balance(field INTEGER,t TEXT,v REAL,depth REAL,PRIMARY KEY(field,t));"
                    )
                i = app.create(
                    Profile(
                        mode="Dry demo",
                        sown=self.n.date(),
                        setup="Measured",
                        initial=17,
                    )
                )
                app.cache.clear()
                event = app.Event(start=self.n, mm=12, minutes=240, method="Drip")
                with patch.object(app, "datetime", wraps=datetime) as dt:
                    dt.now.return_value = self.n
                    app.log(i, event)
                    with self.assertRaises(app.HTTPException):
                        app.log(i, event)
                with patch.object(app, "advise", wraps=advise) as spy:
                    d = app.report()
                    self.assertEqual(list(spy.call_args.args[3].values()), [3] * 4)
                    self.assertTrue(d["urgent"])
                app.undo(i, d["logs"][0][-1])
                self.assertEqual(app.report()["logs"], [])
                with self.assertRaises(app.HTTPException):
                    app.answer(i, app.Question(version=d["version"]))
            finally:
                app.cache.clear()
                os.chdir(old)
