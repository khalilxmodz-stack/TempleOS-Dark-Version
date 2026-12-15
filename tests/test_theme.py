"""Tests for the TempleOS dark palette patcher."""
import unittest

from tools.build_img import DARK_PALETTE_OVERRIDES, theme_source


class ThemePaletteTests(unittest.TestCase):
    def test_all_sixteen_palette_entries_are_defined(self):
        self.assertEqual(set(DARK_PALETTE_OVERRIDES), set(range(16)))
        self.assertEqual(len(set(DARK_PALETTE_OVERRIDES.values())), 16)

    def test_theme_source_replaces_palette_without_changing_layout(self):
        values = ["0x000000000000"] * 16
        source = (
            "prefix\n"
            "public CBGR48 gr_palette_std[COLORS_NUM]={\n"
            + ",".join(values)
            + "};\n"
            "suffix\n"
        ).encode("latin1")

        updated = theme_source(source)
        text = updated.decode("latin1")
        self.assertEqual(len(updated), len(source))
        self.assertTrue(text.startswith("prefix\n"))
        self.assertTrue(text.endswith("suffix\n"))

        initializer = text.split("public CBGR48 gr_palette_std", 1)[1]
        for expected in DARK_PALETTE_OVERRIDES.values():
            self.assertIn(expected, initializer)

    def test_unrelated_palette_text_is_preserved(self):
        source = (
            "before\n"
            "public CBGR48 gr_palette_std[COLORS_NUM]={"
            + ",".join(["0x000000000000"] * 16)
            + "};\n"
            "after\n"
        ).encode("latin1")
        updated = theme_source(source).decode("latin1")
        self.assertTrue(updated.startswith("before\n"))
        self.assertTrue(updated.endswith("after\n"))


if __name__ == "__main__":
    unittest.main()
