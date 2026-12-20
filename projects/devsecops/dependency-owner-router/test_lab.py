import base64
import json
import unittest
from lab import run


def file(value):
    return {"name": "package-lock.json", "base64": base64.b64encode(json.dumps(value).encode()).decode()}


class RouterTest(unittest.TestCase):
    def test_real_npm_workspace_shape(self):
        lock = {"lockfileVersion": 3, "packages": {
            "": {"dependencies": {"ui": "*"}},
            "packages/ui": {"name": "ui", "dependencies": {"lodash": "^4"}},
            "node_modules/ui": {"resolved": "packages/ui", "link": True},
            "node_modules/lodash": {"version": "4.17.21"},
        }}
        manifest = {"component": "lodash", "services": {
            "web": {"path": "", "owner": "UI"},
            "package": {"path": "packages/ui"},
        }}
        out = run({"text": json.dumps(manifest), "files": [file(lock)], "options": {}})
        self.assertEqual(out["matching_installations"], ["node_modules/lodash"])
        self.assertEqual(out["affected"][1]["package_paths"],
                         ["(lockfile root)", "node_modules/ui", "packages/ui", "node_modules/lodash"])
        self.assertEqual(out["affected"][0]["status"], "unassigned")

    def test_bad_lock_version(self):
        with self.assertRaisesRegex(ValueError, "versions 2 and 3"):
            run({"files": [file({"lockfileVersion": 1})]})
