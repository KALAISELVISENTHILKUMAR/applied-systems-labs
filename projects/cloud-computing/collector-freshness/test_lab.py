import json
from pathlib import Path
import unittest
from lab import run


class CollectorTests(unittest.TestCase):
    def test_csv_fresh_stale_and_missing_are_distinct(self):
        result = run({"text": Path("collector-events.csv").read_text(), "options": {
            "as_of":"2026-12-20T10:01:00Z", "expected_collectors":["ingest-1","ingest-2","ingest-3"]}})
        self.assertEqual([c["heartbeat"] for c in result["collectors"]], ["fresh","stale","missing"])
        self.assertEqual(result["collectors"][0]["max_lag_s"], 42)
        self.assertEqual(result["collectors"][1]["samples_without_observed_time"], 1)

    def test_otlp_log_uses_own_timestamps_and_collector_id(self):
        event = {"timeUnixNano":"1000000000","observedTimeUnixNano":"40000000000",
                 "eventName":"example"}
        resource = {"attributes":[{"key":"service.instance.id","value":{"stringValue":"xyz"}}]}
        doc = {"resourceLogs":[{"resource":resource,"scopeLogs":[{"logRecords":[event]}]}]}
        result = run({"text":json.dumps(doc), "options":{"as_of": 45}})
        self.assertEqual(result["collectors"][0]["max_lag_s"], 39)

    def test_future_and_clock_skew_reported_not_counted_as_healthy(self):
        events = [{"collector":"a","kind":"heartbeat","source_time":60,"observed_time":20},
                  {"collector":"a","kind":"heartbeat","source_time":100,"observed_time":101}]
        result = run({"text":json.dumps(events), "options":{"as_of":90}})
        self.assertEqual(result["excluded_after_as_of"], 1)
        self.assertEqual(result["excluded_clock_inconsistency"], 1)
        self.assertEqual(result["collectors"][0]["heartbeat"], "missing")
