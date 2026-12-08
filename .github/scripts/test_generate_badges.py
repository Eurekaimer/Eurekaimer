#!/usr/bin/env python3
"""Tests for local toolbox SVG badge generation."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import generate_badges as gb


class GenerateBadgesTests(unittest.TestCase):
    def test_unique_slugs_and_new_entries(self) -> None:
        slugs = [badge.slug for cat in gb.TOOLBOX for badge in cat.badges]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertIn("emacs", slugs)
        self.assertIn("orca", slugs)

    def test_all_referenced_icons_exist_locally(self) -> None:
        icons = gb.load_icons(gb.DEFAULT_ICONS_PATH)
        needed = {badge.logo for cat in gb.TOOLBOX for badge in cat.badges if badge.logo}
        missing = needed - set(icons)
        self.assertEqual(missing, set())

    def test_generated_svgs_are_valid_xml(self) -> None:
        icons = gb.load_icons(gb.DEFAULT_ICONS_PATH)
        for cat in gb.TOOLBOX:
            for badge in cat.badges:
                svg_path = gb.DEFAULT_OUTPUT_DIR / f"{badge.slug}.svg"
                self.assertTrue(svg_path.exists(), f"Missing generated badge: {svg_path}")
                root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
                self.assertTrue(root.tag.endswith("svg"))
                self.assertEqual(root.attrib.get("height"), "20")
                if badge.logo:
                    self.assertIn(icons[badge.logo], svg_path.read_text(encoding="utf-8"))

    def test_readme_uses_only_local_badges(self) -> None:
        readme = gb.DEFAULT_README_PATH.read_text(encoding="utf-8")
        self.assertNotIn("img.shields.io", readme)
        for cat in gb.TOOLBOX:
            for badge in cat.badges:
                self.assertIn(f'./assets/badges/{badge.slug}.svg', readme)

    def test_offline_regeneration_in_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "badges"
            written = gb.generate_all_badges(
                output_dir=out_dir,
                icons_path=gb.DEFAULT_ICONS_PATH,
                readme_path=None,
                fetch_icons=False,
            )
            expected_count = sum(len(cat.badges) for cat in gb.TOOLBOX)
            self.assertEqual(len(written), expected_count)


if __name__ == "__main__":
    unittest.main()
