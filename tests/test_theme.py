"""Tests for the TempleOS dark palette patcher."""
import unittest

from tools.build_img import DARK_PALETTE_OVERRIDES, theme_source


def _linear_channel(value):
    value /= 65535.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _luminance(color):
    # TempleOS CBGR48 literals store 16-bit R, G and B components.
    color = color.removeprefix("0x")
    red, green, blue = (int(color[i:i + 4], 16) for i in (0, 4, 8))
    return (
        0.2126 * _linear_channel(red)
        + 0.7152 * _linear_channel(green)
        + 0.0722 * _linear_channel(blue)
    )


def _contrast_ratio(first, second):
    brighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (brighter + 0.05) / (darker + 0.05)


class ThemePaletteTests(unittest.TestCase):
    def test_all_sixteen_palette_entries_are_defined(self):
        self.assertEqual(set(DARK_PALETTE_OVERRIDES), set(range(16)))
        self.assertEqual(len(set(DARK_PALETTE_OVERRIDES.values())), 16)

    def test_default_text_foreground_is_bright_against_dark_background(self):
        self.assertGreaterEqual(
            _contrast_ratio(DARK_PALETTE_OVERRIDES[15], DARK_PALETTE_OVERRIDES[0]),
            10.0,
        )

    def test_all_text_and_syntax_colors_meet_aa_contrast_on_dark_background(self):
        background = DARK_PALETTE_OVERRIDES[0]
        for index in range(1, 16):
            with self.subTest(palette_index=index):
                self.assertGreaterEqual(
                    _contrast_ratio(DARK_PALETTE_OVERRIDES[index], background),
                    4.5,
                )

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
