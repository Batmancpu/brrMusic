import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("public_build", Path(__file__).with_name("prepare-public-build.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PublicBuildTests(unittest.TestCase):
    def test_required_renderer_becomes_optional(self):
        source = 'include(":sharedUi")\n' + mod.REQUIRED + '\ninclude(":app")\n'
        expected = 'include(":sharedUi")\n' + mod.OPTIONAL + '\ninclude(":app")\n'
        self.assertEqual(mod.public_settings(source), expected)
        self.assertEqual(mod.public_settings(expected), expected)

    def test_old_upstream(self):
        self.assertEqual(mod.public_settings('include(":app")'), 'include(":app")')

    def test_unknown_configuration_rejected(self):
        with self.assertRaises(SystemExit):
            mod.public_settings('include(":applemusicblur")')
