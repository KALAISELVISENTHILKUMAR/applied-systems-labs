import json
import unittest
from lab import run

def call(rows, expected=None, prior=None, **options):
    return run({"text": json.dumps({"heartbeats": rows, "expected_services": expected or [],
                                    "prior_states": prior or {}}),
                "options": dict(now="2026-05-01T12:00:00Z", **options)})

def hb(name, at):
    return {"service": name, "timestamp": at}

class HeartbeatTests(unittest.TestCase):
    def test_offsets_thresholds_and_missing(self):
        output = call([hb("a", "2026-05-01T12:58:00+01:00"),
                       hb("b", "2026-05-01T11:55:00Z")], expected=["zzz"])
        self.assertEqual([(x["service"], x["state"]) for x in output["services"]],
                         [("a", "stale"), ("b", "down"), ("zzz", "unknown")])

    def test_late_future_is_ignored_and_prior_hysteresis_works(self):
        output = call([hb("edge", "2026-05-01T11:59:40Z"), hb("edge", "2026-05-01T12:01:00Z"),
                       hb("edge", "2026-05-01T11:59:20Z")], prior={"edge": "down"},
                      recover_seconds=10)
        self.assertEqual(output["ignored_future_heartbeats"], 1)
        edge = output["services"][0]
        self.assertEqual((edge["state"], edge["age_seconds"], edge["changed"]),
                         ("stale", 20.0, True))

    def test_rejects_naive_and_bad_threshold(self):
        with self.assertRaises(ValueError):
            call([hb("api", "2026-05-01T12:07:00")])
        with self.assertRaises(ValueError):
            call([], expected=["api"], stale_seconds=200, down_seconds=100)
