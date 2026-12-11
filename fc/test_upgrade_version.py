import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("identity", Path(__file__).with_name("release-candidate.py"))
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)

class UpgradeVersionTests(unittest.TestCase):
    props = {"upstreamVersion":"16.1.0","revision":"8","versionCode":"96","versionName":"16.1.0.8"}
    def test_same_reviewed_series(self):
        self.assertEqual(identity.candidate(self.props,"v16.1.0.8","16.1.0"), (97,"16.1.0.9",9))
    def test_new_reviewed_series(self):
        self.assertEqual(identity.candidate(self.props,"v16.1.0.8","16.2.0"), (97,"16.2.0.1",1))
    def test_stale_metadata(self):
        with self.assertRaises(ValueError):
            identity.candidate(self.props,"v16.1.0.9","16.1.0")
    def test_downgrade(self):
        with self.assertRaises(ValueError):
            identity.candidate(self.props,"v16.1.0.8","16.0.9")
