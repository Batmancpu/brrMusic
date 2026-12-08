"""Regression checks for the build-time brrMusic visual identity."""
import importlib.util
import unittest
import sys
from xml.etree import ElementTree as ET
sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
import icons
from pathlib import Path

MODULE = Path(__file__).with_name("makeover.py")
SPEC = importlib.util.spec_from_file_location("brr_makeover", MODULE)
makeover = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(makeover)


class MakeoverTests(unittest.TestCase):
    def test_ui_brand_text_only(self):
        sample = (
            'val heading = "Welcome to Zenith"\n'
            'val internal = "com.music.zenith"\n'
            'val upstream = "https://github.com/rezapranata089-bit/Zenith"\n'
            'val uri = "Music/Zenith"\n'
            'val type = ZenithIcons.Play\n'
        )
        edited = makeover.kotlin_ui_copy(sample)
        self.assertIn('"Welcome to brrMusic"', edited)
        self.assertIn('"com.music.zenith"', edited)
        self.assertIn('rezapranata089-bit/Zenith', edited)
        self.assertIn('"Music downloads"', edited)
        self.assertIn('ZenithIcons.Play', edited)

    def test_direct_launch_removes_branded_splash_and_frame_gate(self):
        sample = (
            "import com.music.zenith.ui.screens.AppSplash\n"
            "class MainActivity {\n"
            "        setContent {\n"
            "            AppSplash(\n"
            "                mark = { size ->\n"
            "                    setImageResource(R.drawable.splash_logo_dark_glass)\n"
            "                },\n"
            "            )\n"
            "            // The splash is drawn alone on first frame\n"
            "            var contentReady = true\n"
            "            withFrameNanos { }\n"
            "            if (!contentReady) return@setContent\n"
            "            DrawMainApp()\n"
            "        }\n"
            "}\n"
        )
        edited = makeover.remove_startup_overlay(sample)
        self.assertIn("setContent {\n            DrawMainApp()", edited)
        self.assertNotIn("AppSplash", edited)
        self.assertNotIn("contentReady", edited)
        self.assertNotIn("withFrameNanos", edited)

    def test_direct_launch_fail_closed_on_changed_upstream(self):
        with self.assertRaises(SystemExit):
            makeover.remove_startup_overlay("setContent { AppSplash() }")

    def test_all_mark_variants_use_same_note(self):
        for mode in icons.PALETTES:
            for plate in (False, True):
                v = icons.foreground(mode, plate)
                ET.fromstring(v)
                self.assertIn(icons.NOTE, v)
            ET.fromstring(icons.background(mode))
        for launcher in (True, False):
            v = icons.mask(launcher)
            ET.fromstring(v)
            self.assertIn(icons.NOTE, v)
            self.assertNotIn("gradient", v)
            self.assertEqual(v.count("<path "), 1)
        self.assertIn('@drawable/ic_logo', icons.adaptive('bg', 'fg'))

    def test_svg_assets_use_note(self):
        for mode in icons.PALETTES:
            for transparent in (True, False):
                svg = icons.svg_asset(mode, transparent)
                ET.fromstring(svg)
                self.assertIn(icons.NOTE, svg)

    def test_adaptive_note_safe_zone(self):
        for x,y in icons.polygon(icons.NOTE, icons.SCALE, icons.TX, icons.TY):
            self.assertLess((x-54)**2+(y-54)**2, 33**2)

    def test_raster_sizes_and_masks(self):
        for size in (48, 72, 96, 144, 192, 512):
            for circle in (True, False):
                image = icons.raster(size=size, circle=circle)
                self.assertEqual(image.size, (size, size))
                self.assertEqual(image.getpixel((0,0))[3], 0)
                self.assertEqual(image.getpixel((size//2,size//2))[3], 255)

    def test_fail_closed_for_missing_single_match(self):
        with self.assertRaises(SystemExit):
            makeover.once("no matching text", "unavailable", "new", "unit test")


if __name__ == "__main__":
    unittest.main()
