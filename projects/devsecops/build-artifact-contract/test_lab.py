import base64
import io
import unittest
import zipfile
from lab import run


def upload(rows):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, body in rows.items():
            z.writestr(name, body)
    return {"name": "build.zip", "base64": base64.b64encode(buf.getvalue()).decode()}


class ContractTest(unittest.TestCase):
    def test_archive_coverage(self):
        f = upload({"logs/build.log": "output", "reports/junit.xml": ""})
        out = run({"text": '{"required":["logs/build.log","reports/junit.xml","report.txt"]}',
                   "files": [f], "options": {}})["archives"][0]
        self.assertEqual(out["coverage_percent"], 33.3)
        self.assertEqual([row["status"] for row in out["checks"]], ["listed", "missing", "too_small"])

    def test_traversal_rejected_without_extracting(self):
        f = upload({"../bad.txt": "bad"})
        with self.assertRaisesRegex(ValueError, "safe relative"):
            run({"text": '{"required":["report.txt"]}', "files": [f], "options": {}})
