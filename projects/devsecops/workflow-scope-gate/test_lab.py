import base64
import importlib.util
import json
import unittest
from lab import run


def review(workflow):
    return run({"text": json.dumps({"jobs": {"test": {"contents": "read"}}}),
                "files": [{"name": "ci.yml", "base64": base64.b64encode(workflow).decode()}],
                "options": {}})


class ScopeTest(unittest.TestCase):
    def test_json_github_action_shape(self):
        value = {"on": "push", "permissions": {"contents": "write"},
                 "jobs": {"test": {"runs-on": "ubuntu-latest", "steps": [{"run": "pytest"}]}}}
        out = review(json.dumps(value).encode())
        self.assertEqual(out["findings"][0]["granted"], "write")
        value["jobs"]["test"]["permissions"] = {}
        self.assertEqual(review(json.dumps(value).encode())["findings"], [])
        del value["jobs"]["test"]["permissions"], value["permissions"]
        self.assertEqual(review(json.dumps(value).encode())["findings"][0]["issue"],
                         "implicit_provider_default_unverified")

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "optional YAML support")
    def test_yaml_and_alias_rejection(self):
        inp = b'on: push\npermissions:\n  contents: read\njobs:\n  test:\n    runs-on: ubuntu-latest\n'
        self.assertEqual(review(inp)["findings"], [])
        with self.assertRaisesRegex(ValueError, "anchors"):
            review(b'permissions: &scopes {}\njobs:\n  test:\n    permissions: *scopes\n')
