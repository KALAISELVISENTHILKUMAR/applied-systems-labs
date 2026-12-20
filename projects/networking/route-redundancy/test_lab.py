import json
import unittest
from lab import run

def call(edges, **settings):
    return run({"text": json.dumps(dict(start="office", end="files", links=edges, **settings))})

DIAMOND = [["office", "a"], ["office", "b"], ["a", "files"], ["b", "files"]]

class RouteTests(unittest.TestCase):
    def test_preferred_path_has_single_link_failover(self):
        report = call(DIAMOND)
        self.assertEqual(report["baseline_path"], ["office", "a", "files"])
        self.assertTrue(report["survives_any_one_active_link_failure"])
        self.assertEqual(report["single_link_checks"][0]["alternate_path"],
                         ["office", "b", "files"])

    def test_maintenance_reroutes_but_eliminates_redundancy(self):
        report = call(DIAMOND, offline_nodes=["a"])
        self.assertEqual(report["status"], "rerouted")
        self.assertEqual(report["maintenance_path"], ["office", "b", "files"])
        self.assertFalse(report["survives_any_one_active_link_failure"])

    def test_maintenance_disconnection_and_invalid_inventory(self):
        report = call(DIAMOND, offline_links=[["office", "a"], ["office", "b"]])
        self.assertEqual(report["status"], "maintenance_disconnected")
        self.assertIsNone(report["maintenance_path"])
        with self.assertRaises(ValueError):
            call(DIAMOND, offline_links=[["a", "b"]])
