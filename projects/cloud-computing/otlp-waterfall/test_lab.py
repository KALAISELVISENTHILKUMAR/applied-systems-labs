import json
from pathlib import Path
import unittest
from lab import run


class OtlpTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(Path("otlp-export.json").read_text())

    def test_resource_groups_overlap_and_status(self):
        trace = run({"text": json.dumps(self.doc)})["traces"][0]
        self.assertEqual(trace["elapsed_ms"], 100)
        self.assertEqual(trace["self_ms_by_service"], {"edge": 20, "storage": 100})
        self.assertEqual(trace["error_spans"], 1)

    def test_missing_parent_survives(self):
        span = self.doc["resourceSpans"][1]["scopeSpans"][0]["spans"][0]
        span["parentSpanId"] = "f"*16
        trace = run({"text": json.dumps(self.doc)})["traces"][0]
        self.assertEqual(trace["orphan_span_ids"], ["2"*16])

    def test_json_lines_and_duplicate(self):
        line = json.dumps(self.doc)
        result = run({"text":line + "\n" + line})
        self.assertEqual(result["duplicate_spans"], 3)

    def test_parent_cycle_rejected(self):
        root = self.doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
        root["parentSpanId"] = "2"*16
        with self.assertRaisesRegex(ValueError, "cycle"):
            run({"text": json.dumps(self.doc)})
