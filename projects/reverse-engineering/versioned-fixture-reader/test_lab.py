import base64
import unittest
from lab import run


def upload(name, data):
    return {"name": name, "base64": base64.b64encode(data).decode("ascii")}

from lab import HEADER, V1, V2


class VersionLabTests(unittest.TestCase):
    def test_real_migration_roundtrip(self):
        source = HEADER.pack(b"FXPK", 1, 2) + V1.pack(9, 0) + V1.pack(17, 2)
        with self.assertRaisesRegex(ValueError, "fill_sample_ms"):
            run({"files": [upload("one.fxpk", source)], "options": {"target_version": 2}})
        migrated = run({"files": [upload("one.fxpk", source)],
                        "options": {"target_version": 2, "fill_sample_ms": 42}})["migration"]
        result = run({"files": [upload("one.fxpk", source), {"name": "two.fxpk", "base64": migrated["base64"]}]})
        self.assertEqual(result["difference_count"], 2)
        self.assertEqual(result["differences"][1]["fields"], ["sample_ms"])
        decoded = run({"files": [{"name": "two.fxpk", "base64": migrated["base64"]}]})
        self.assertEqual(decoded["records"][0]["sample_ms"], 42)

    def test_compare_ids(self):
        one = HEADER.pack(b"FXPK", 2, 2) + V2.pack(1, 0, 5) + V2.pack(3, 1, 10)
        two = HEADER.pack(b"FXPK", 2, 2) + V2.pack(2, 0, 5) + V2.pack(3, 2, 10)
        out = run({"files": [upload("a", one), upload("b", two)]})
        self.assertEqual([x["kind"] for x in out["differences"]], ["removed", "added", "changed"])

    def test_detect_bad_count(self):
        with self.assertRaisesRegex(ValueError, "record count"):
            run({"files": [upload("one.fxpk", HEADER.pack(b"FXPK", 1, 9))]})
