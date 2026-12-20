import unittest, os, json
from unittest.mock import patch
import assistant
import test_v3


class Chat(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, GEMINI_API_KEY="")
        self.env.start()
        self.addCleanup(self.env.stop)
        self.d = test_v3.Test().case("Rain demo")
        self.h = []

    def ask(self, q):
        a = assistant.explain(self.d, q, self.h)
        self.h.append(dict(question=q, topic=a["topic"]))
        return a["text"]

    def test_original_question(self):
        a = self.ask("What's the expected rainfall today?")
        self.assertIn("16.0 mm", a)
        for bad in (
            "stress",
            "threshold",
            "Apply",
            "Wait",
            "moisture",
            "pump",
            "48 hours",
        ):
            self.assertNotIn(bad, a)
        self.assertIn("0.0 mm", self.ask("And tomorrow?"))
        self.assertIn("16.0 mm", self.ask("Next 48 hours?"))
        self.assertIn("64,750", self.ask("In litres?"))
        self.assertIn("4,046.856", self.ask("How did you calculate that?"))

    def test_time(self):
        self.assertIn("14:00", self.ask("When will it rain?"))
        self.assertIn("drainage", self.ask("What about drainage?"))
        self.ask("How much rainfall today?")
        self.assertIn("hourly", self.ask("How did you calculate that?"))

    def test_midnight(self):
        for h in range(24):
            self.d.update(time=f"2026-12-31T{h:02d}:00:00", rain=[1] * 48)
            r = assistant.rainfall(self.d)
            self.assertEqual([t[1] for t in r.values()], [24 - h, 24, 24, 48])

    def test_change_topic(self):
        self.ask("Rain today?")
        self.assertIn("threshold", self.ask("How much moisture is left in my soil?"))
        self.assertIn("growing degree", self.ask("What stage is my crop in?"))
        self.assertIn(
            "crop water use", self.ask("How much water does my crop need today?")
        )
        self.assertIn("FAO-56", self.ask("How did you calculate that?"))

    def test_observed(self):
        self.assertIn("gauge", self.ask("How much rain actually fell?"))
        self.assertIn("probability", self.ask("Chance of rain?"))
        self.assertIn("48 hours", self.ask("Rain next week?"))

    def test_daily(self):
        s = self.ask("")
        self.assertIn(self.d["action"], s)
        self.assertIn("Tomorrow", s)
        self.assertIn("today", s)

    def test_response(self):
        os.environ["GEMINI_API_KEY"] = "fake"
        with patch("google.genai.Client") as client, patch.object(assistant, "explain", assistant.explain_daily):
            create = client.return_value.__enter__.return_value.interactions.create
            assistant.generate.cache_clear()
            create.return_value.output_text = json.dumps(
                dict(
                    topic="today",
                    reply="For {{period}}, the forecast shows {{amount}}.",
                )
            )
            self.assertIn("16.0 mm", self.ask("Rainfall today?"))
            self.assertEqual(create.call_args.kwargs["timeout"], 60)
            create.return_value.output_text = json.dumps(
                dict(
                    topic="tomorrow",
                    reply="The forecast shows {{amount}} for {{period}}. Apply 90 mm.",
                )
            )
            self.assertNotIn("90 mm", self.ask("And tomorrow?"))
            payload = create.call_args.kwargs["input"]
            self.assertIn("Rainfall today?", payload)
            self.assertNotIn("North field", payload)
            create.return_value.output_text = json.dumps(
                dict(topic="moisture", reply="{{fact}}")
            )
            self.assertNotIn("stress", self.ask("Tomorrow's rain?"))
            create.side_effect = TimeoutError()
            self.assertIn("threshold", self.ask("Soil moisture?"))
            assistant.generate.cache_clear()

    def test_checked_wording(self):
        f = assistant.facts(self.d)
        slots = assistant.templates(self.d, f)
        for k, v in slots.items():
            if "fact" in v:
                self.assertEqual(assistant.render(k, "{{fact}}", v), f[k])
        for bad in [
            "{{amount}}",
            "No rain for {{period}} {{amount}}",
            "forecast {{amount}} {{period}} 999",
            "{{amount}} {{amount}} {{period}}",
        ]:
            with self.assertRaises(ValueError):
                assistant.render("today", bad, slots["today"])
