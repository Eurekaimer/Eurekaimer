#!/usr/bin/env python3
"""Tests for local toolbox SVG badge generation."""

from __future__ import annotations

from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

import generate_badges as gb


class GenerateBadgesTests(unittest.TestCase):
    def test_unique_slugs_and_new_entries(self) -> None:
        slugs = [badge.slug for cat in gb.TOOLBOX for badge in cat.all_badges()]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertIn("emacs", slugs)
        self.assertIn("orca", slugs)
        self.assertIn("yohaku", slugs)
        self.assertIn("gemini", slugs)
        self.assertNotIn("readest", slugs)
        self.assertNotIn("foliate", slugs)

    def test_grouped_categories_render_every_badge(self) -> None:
        grouped = [cat for cat in gb.TOOLBOX if cat.groups]
        self.assertTrue(grouped)
        for cat in grouped:
            self.assertEqual(cat.badges, ())
            self.assertEqual(len(cat.all_badges()), sum(len(g.badges) for g in cat.groups))
        tree = gb.render_toolbox_tree()
        for cat in gb.TOOLBOX:
            for badge in cat.all_badges():
                self.assertIn(f'./assets/badges/{badge.slug}.svg', tree)
        rows = gb.toolbox_tree_rows()
        self.assertEqual(len(rows), len(gb.TOOLBOX) + sum(len(c.groups) for c in gb.TOOLBOX if c.groups))
        self.assertEqual(rows[0][0], "├── ")
        self.assertEqual(rows[-1][0], "└── ")
        for prefix, label, badges in rows:
            self.assertTrue(label)
        self.assertIn("└──&nbsp;", tree)
        self.assertIn("<br><samp>│", tree)
        self.assertNotIn("<br><img", tree)
        self.assertNotIn("<table", tree)

    def test_badge_pixel_width_matches_generated_svg(self) -> None:
        for cat in gb.TOOLBOX:
            for badge in cat.all_badges():
                svg = (gb.DEFAULT_OUTPUT_DIR / f"{badge.slug}.svg").read_text(encoding="utf-8")
                declared = int(re.search(r'width="(\d+)"', svg).group(1))
                self.assertEqual(declared, gb.badge_pixel_width(badge), badge.slug)

    def test_all_referenced_icons_exist_locally(self) -> None:
        icons = gb.load_icons(gb.DEFAULT_ICONS_PATH)
        needed = {badge.logo for cat in gb.TOOLBOX for badge in cat.all_badges() if badge.logo}
        missing = needed - set(icons)
        self.assertEqual(missing, set())

    def test_generated_svgs_are_valid_xml(self) -> None:
        icons = gb.load_icons(gb.DEFAULT_ICONS_PATH)
        for cat in gb.TOOLBOX:
            for badge in cat.all_badges():
                svg_path = gb.DEFAULT_OUTPUT_DIR / f"{badge.slug}.svg"
                self.assertTrue(svg_path.exists(), f"Missing generated badge: {svg_path}")
                svg_text = svg_path.read_text(encoding="utf-8")
                root = ET.fromstring(svg_text)
                self.assertTrue(root.tag.endswith("svg"))
                self.assertEqual(root.attrib.get("height"), "20")
                if badge.logo:
                    logo = gb.render_logo(icons[badge.logo], gb.normalize_color(badge.logo_color))
                    self.assertIn(logo, svg_text)
                    self.assertNotIn("{color}", svg_text)

    def test_readme_uses_only_local_badges(self) -> None:
        readme = gb.DEFAULT_README_PATH.read_text(encoding="utf-8")
        self.assertNotIn("img.shields.io", readme)
        for cat in gb.TOOLBOX:
            for badge in cat.all_badges():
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
            expected_count = sum(len(cat.all_badges()) for cat in gb.TOOLBOX)
            self.assertEqual(len(written), expected_count)


if __name__ == "__main__":
    unittest.main()
