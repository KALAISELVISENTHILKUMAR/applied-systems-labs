import json
import unittest
from lab import run

def entry(duration, phases):
    return {"time": duration, "timings": phases,
            "request": {"url": "https://example.test/private?q=SECRET",
                        "headers": [{"name": "Authorization", "value": "SECRET"}],
                        "cookies": [{"name":"secret", "value":"SECRET"}]},
            "response": {"content": {"text": "SECRET"}}}

def call(rows):
    return run({"text": json.dumps({"log": {"entries": rows}})})

class HarTests(unittest.TestCase):
    def test_percentiles_redaction_and_phase_availability(self):
        result = call([entry(20, {"dns": -1, "wait": 20}),
                       entry(80, {"dns": 10, "connect": 40, "ssl": 32, "wait": 30})])
        self.assertEqual(result["requests"], {"samples": 2, "p50_ms": 20, "p95_ms": 80})
        self.assertEqual(result["phases"]["dns"]["samples"], 1)
        self.assertEqual(result["representative_p95"],
                         {"entry": 2, "time_ms": 80, "largest_phase": "connect",
                          "largest_phase_ms": 40})
        self.assertNotIn("SECRET", json.dumps(result))
        self.assertNotIn("example.test", json.dumps(result))

    def test_tls_is_not_used_as_independent_bottleneck(self):
        result = call([entry(40, {"ssl": 38, "wait": 2})])
        self.assertEqual(result["representative_p95"]["largest_phase"], "wait")

    def test_invalid_timing_has_no_input_echo(self):
        with self.assertRaisesRegex(ValueError, r"^Entry 1: (Timing|Use)"):
            call([entry(20, {"wait": "sensitive input"})])
