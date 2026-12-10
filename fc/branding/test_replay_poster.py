"""Regression tests for upstream replay poster branding variants."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("brand_apply", Path(__file__).with_name("apply.py"))
brand = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brand)


class ReplayPosterTests(unittest.TestCase):
    def test_legacy(self):
        text = (
            '    canvas.drawText("Zenith", w - MARGIN, 150f, brand)\n'
            '    drawLogo(canvas, context, w - MARGIN - brand.measureText("Zenith") - LOGO_GAP, 150f)\n'
            '    canvas.drawText("Zenith", POSTER_W - MARGIN, 132f, brand)\n'
            '    val wordWidth = brand.measureText("Zenith")\n'
            '    drawLogo(canvas, context, POSTER_W - MARGIN - wordWidth - LOGO_GAP, 132f)\n'
        )
        result = brand.replay_poster(text, "fixture")
        self.assertEqual(result.count('"brrMusic"'), 2)
        self.assertNotIn("drawLogo", result)

    def test_multiline_music_and_unrelated_art(self):
        text = (
            '    canvas.drawText("Music", w - MARGIN, 150f, brand)\n'
            '    drawLogo(\n        canvas,\n        context,\n'
            '        w - MARGIN - brand.measureText("Music") - LOGO_GAP,\n'
            '        155f,\n        width = 66f,\n        height = 44f,\n    )\n'
            '    canvas.drawText("Music", POSTER_W - MARGIN, 132f, brand)\n'
            '    // Poster header mark.\n'
            '    val wordWidth = brand.measureText("Music")\n'
            '    drawLogo(\n        canvas,\n        context,\n'
            '        POSTER_W - MARGIN - wordWidth - LOGO_GAP,\n'
            '        137f,\n        width = 66f,\n        height = 44f,\n    )\n'
            '    drawLogo(canvas, context, 20f, 30f)\n'
        )
        result = brand.replay_poster(text, "fixture")
        self.assertEqual(result.count('"brrMusic"'), 2)
        self.assertIn("drawLogo(canvas, context, 20f, 30f)", result)
        self.assertEqual(result.count("drawLogo"), 1)

    def test_unknown_layout_fails(self):
        with self.assertRaises(SystemExit):
            brand.replay_poster('    canvas.drawText("Music", w - MARGIN, 150f, brand)\n', "fixture")
