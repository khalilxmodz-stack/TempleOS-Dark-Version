"""Tests for the TempleOS Dracula palette and default UI patches."""
import unittest

from tools.build_img import DARK_PALETTE_OVERRIDES, theme_source
from tools.dracula_theme import patch_theme_source_file


def _linear_channel(value):
    value /= 65535.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _luminance(color):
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


class DraculaPaletteTests(unittest.TestCase):
    def test_all_sixteen_palette_entries_are_defined_and_distinct(self):
        self.assertEqual(set(DARK_PALETTE_OVERRIDES), set(range(16)))
        self.assertEqual(len(set(DARK_PALETTE_OVERRIDES.values())), 16)

    def test_default_foreground_has_strong_contrast(self):
        self.assertGreaterEqual(
            _contrast_ratio(DARK_PALETTE_OVERRIDES[15], DARK_PALETTE_OVERRIDES[0]),
            10.0,
        )

    def test_all_palette_colors_meet_aa_contrast_on_dracula_background(self):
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


    def test_grpalette_source_uses_dracula_values(self):
        values = ["0x000000000000"] * 16
        source = (
            "public CBGR48 gr_palette_std[COLORS_NUM]={"
            + ",".join(values)
            + "};"
        ).encode("latin1")
        first = patch_theme_source_file("Adam/Gr/GrPalette.HC", source)
        second = patch_theme_source_file("Adam/Gr/GrPalette.HC", first)
        self.assertEqual(first, second)
        for expected in DARK_PALETTE_OVERRIDES.values():
            self.assertIn(expected.encode("ascii"), first)

class DraculaRuntimeSourceTests(unittest.TestCase):
    HOME_SYS = (
        "U0 UserStartUp()\n{//user task\n"
        "  DocTermNew;\n"
        "  Type(\"start\");\n"
        "}\n\n"
        "U0 SrvStartUp()\n{//service task\n"
        "  DocTermNew;\n"
        "}\n"
    ).encode("latin1")

    def test_user_and_service_terminals_get_dark_attributes_idempotently(self):
        first = patch_theme_source_file("HomeSys.HC", self.HOME_SYS)
        second = patch_theme_source_file("Home/HomeSys.HC", first)
        text = first.decode("latin1")
        self.assertEqual(first, second)
        self.assertEqual(text.count("Fs->text_attr=BLACK<<4+WHITE;"), 2)

    def test_new_doldoc_documents_get_dark_default(self):
        source = b"s->cur_text_attr=s->dft_text_attr=DOC_ATTR_DFT_TEXT;\n"
        updated = patch_theme_source_file("Adam/DolDoc/DocNew.HC", source)
        self.assertIn(b"s->cur_text_attr=s->dft_text_attr=BLACK<<4+WHITE;", updated)
        self.assertEqual(
            patch_theme_source_file("Adam/DolDoc/DocNew.HC", updated), updated
        )

    def test_wallpaper_uses_dracula_dark_surface_and_accents(self):
        source = (
            b"_task->text_attr=BLUE<<4+WHITE;\n"
            b"BLUE<<4+YELLOW BLUE<<4+BROWN BLUE<<4+RED BLUE<<4+WHITE\n"
        )
        updated = patch_theme_source_file("Adam/WallPaper.HC", source)
        self.assertIn(b"_task->text_attr=BLACK<<4+WHITE;", updated)
        self.assertIn(b"BLACK<<4+CYAN", updated)
        self.assertNotIn(b"BLUE<<4+", updated)
        self.assertEqual(patch_theme_source_file("Adam/WallPaper.HC", updated), updated)

    def test_menu_has_dark_surface_and_dracula_purple_accent(self):
        source = b"m->attr =BLUE<<4+YELLOW;\n"
        updated = patch_theme_source_file("Adam/Menu.HC", source)
        self.assertEqual(updated, b"m->attr =BLACK<<4+BLUE;\n")

    def test_kernel_source_default_task_attribute_is_dark(self):
        source = b"  task->text_attr\t=WHITE<<4+BLUE;\n"
        updated = patch_theme_source_file("Kernel/KTask.HC", source)
        self.assertIn(b"task->text_attr\t=BLACK<<4+WHITE;", updated)
        self.assertEqual(patch_theme_source_file("Kernel/KTask.HC", updated), updated)


if __name__ == "__main__":
    unittest.main()
