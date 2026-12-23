"""Dracula palette and runtime-source patches for TempleOS."""
from __future__ import annotations

import re


# TempleOS CBGR48 RGB values, mapped to Dracula colors.
DARK_PALETTE_OVERRIDES = {
    0: "0x28282A2A3636",  # Background #282A36
    1: "0xBDBD9393F9F9",  # Purple #BD93F9
    2: "0x5050FAFA7B7B",  # Green #50FA7B
    3: "0x8B8BE9E9FDFD",  # Cyan #8BE9FD
    4: "0xFFFF55555555",  # Red #FF5555
    5: "0xFFFF7979C6C6",  # Pink #FF79C6
    6: "0xFFFFB8B86C6C",  # Orange #FFB86C
    7: "0xD8D8D9D9E3E3",  # Foreground gray #D8D9E3
    8: "0xA0A0A4A4B8B8",  # Muted gray #A0A4B8
    9: "0xD6D6ACACFFFF",  # Light purple #D6ACFF
    10: "0x6969FFFF9494", # Light green #69FF94
    11: "0xA4A4FFFFFFFF", # Light cyan #A4FFFF
    12: "0xFFFF6E6E6E6E", # Light red #FF6E6E
    13: "0xFFFF9292DFDF", # Light pink #FF92DF
    14: "0xFFFFFFFFA5A5", # Yellow #FFFFA5
    15: "0xF8F8F8F8F2F2", # White #F8F8F2
}


def theme_source(source: bytes) -> bytes:
    """Patch the standard TempleOS palette with Dracula colors."""
    text = source.decode("latin1")
    pattern = re.compile(
        r"public\s+CBGR48\s+gr_palette_std\s*\[\s*COLORS_NUM\s*\]\s*=\s*\{.*?\};",
        re.DOTALL,
    )
    match = pattern.search(text)
    if not match or len(pattern.findall(text)) != 1:
        raise ValueError("Expected exactly one gr_palette_std initializer")

    initializer = match.group(0)
    values = list(re.finditer(r"0x[0-9A-Fa-f]{12}", initializer))
    if len(values) != 16:
        raise ValueError(f"Expected 16 palette values, found {len(values)}")

    if all(
        values[index].group(0).casefold() == replacement.casefold()
        for index, replacement in DARK_PALETTE_OVERRIDES.items()
    ):
        return source

    for index, replacement in sorted(DARK_PALETTE_OVERRIDES.items(), reverse=True):
        old = values[index]
        initializer = initializer[:old.start()] + replacement + initializer[old.end():]

    updated = text[:match.start()] + initializer + text[match.end():]
    if any(
        value.encode("ascii") not in updated.encode("latin1")
        for value in DARK_PALETTE_OVERRIDES.values()
    ):
        raise ValueError("Complete Dracula palette substitutions were not applied")
    return updated.encode("latin1")


def _patch_startup_function(text: str, function_name: str) -> str:
    signature = f"U0 {function_name}()"
    start = text.find(signature)
    if start < 0:
        raise ValueError(f"HomeSys.HC is missing {function_name}()")

    next_function = re.search(
        r"\nU0\s+[A-Za-z_]\w*\s*\(", text[start + len(signature):]
    )
    end = start + len(signature) + next_function.start() if next_function else len(text)
    block = text[start:end]

    new_line = "  Fs->text_attr=BLACK<<4+WHITE;"
    if new_line in block:
        return text
    anchor = "  DocTermNew;"
    if block.count(anchor) != 1:
        raise ValueError(f"{function_name}(): expected one DocTermNew; anchor")

    replacement = "  Fs->text_attr=BLACK<<4+WHITE;\n" + anchor
    block = block.replace(anchor, replacement, 1)
    return text[:start] + block + text[end:]


def patch_home_system(source: bytes) -> bytes:
    """Start user and service terminals with black backgrounds and light text."""
    text = source.decode("latin1")
    text = _patch_startup_function(text, "UserStartUp")
    text = _patch_startup_function(text, "SrvStartUp")
    return text.encode("latin1")


def patch_docnew(source: bytes) -> bytes:
    """Make new DolDoc windows and popups use light-on-dark defaults."""
    text = source.decode("latin1")
    old = "s->cur_text_attr=s->dft_text_attr=DOC_ATTR_DFT_TEXT;"
    new = "s->cur_text_attr=s->dft_text_attr=BLACK<<4+WHITE;"
    if old in text:
        if text.count(old) != 1:
            raise ValueError("DocNew.HC has an ambiguous default text-attribute anchor")
        text = text.replace(old, new, 1)
    elif text.count(new) != 1:
        raise ValueError("DocNew.HC default text-attribute anchor was not found")
    return text.encode("latin1")


def patch_wallpaper(source: bytes) -> bytes:
    """Use Dracula dark surfaces and accents in the desktop status overlay."""
    text = source.decode("latin1")
    old_default = "_task->text_attr=BLUE<<4+WHITE;"
    new_default = "_task->text_attr=BLACK<<4+WHITE;"
    if old_default in text:
        text = text.replace(old_default, new_default, 1)
    elif new_default not in text:
        raise ValueError("WallPaper.HC task text-attribute anchor was not found")

    replacements = (
        ("BLUE<<4+WHITE", "BLACK<<4+CYAN"),
        ("BLUE<<4+YELLOW", "BLACK<<4+YELLOW"),
        ("BLUE<<4+BROWN", "BLACK<<4+BROWN"),
        ("BLUE<<4+RED", "BLACK<<4+RED"),
    )
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new)
        elif new not in text:
            raise ValueError(f"WallPaper.HC color anchor missing: {old}")
    return text.encode("latin1")


def patch_menu(source: bytes) -> bytes:
    """Give pull-down menus a dark surface and Dracula-purple foreground."""
    text = source.decode("latin1")
    old = "m->attr =BLUE<<4+YELLOW;"
    new = "m->attr =BLACK<<4+BLUE;"
    if old in text:
        if text.count(old) != 1:
            raise ValueError("Menu.HC has an ambiguous default menu color")
        text = text.replace(old, new, 1)
    elif text.count(new) != 1:
        raise ValueError("Menu.HC default menu color anchor was not found")
    return text.encode("latin1")


def patch_ktask(source: bytes) -> bytes:
    """Change the kernel source default used by newly spawned tasks."""
    text = source.decode("latin1")
    old_pattern = re.compile(
        r"(?m)^([ \t]*task->text_attr[ \t]*=[ \t]*)WHITE<<4\+BLUE;"
    )
    matches = list(old_pattern.finditer(text))
    new_pattern = re.compile(
        r"(?m)^[ \t]*task->text_attr[ \t]*=[ \t]*BLACK<<4\+WHITE;"
    )
    if len(matches) == 1:
        match = matches[0]
        text = text[:match.start()] + match.group(1) + "BLACK<<4+WHITE;" + text[match.end():]
    elif len(matches) != 0 or len(new_pattern.findall(text)) != 1:
        raise ValueError("KTask.HC default text-attribute anchor was not found uniquely")
    return text.encode("latin1")


def patch_theme_source_file(path: str, source: bytes) -> bytes:
    """Apply a named Dracula patch to one TempleOS source file."""
    normalized = str(path).replace("\\", "/").casefold()
    if normalized.endswith(".z"):
        normalized = normalized[:-2]
    if normalized.rsplit("/", 1)[-1] in ("grpalette.hc", "grpalette.hc.z"):
        return theme_source(source)
    if normalized.rsplit("/", 1)[-1] == "homesys.hc":
        return patch_home_system(source)
    if normalized.endswith("adam/doldoc/docnew.hc"):
        return patch_docnew(source)
    if normalized.endswith("adam/wallpaper.hc"):
        return patch_wallpaper(source)
    if normalized.endswith("adam/menu.hc"):
        return patch_menu(source)
    if normalized.endswith("kernel/ktask.hc"):
        return patch_ktask(source)
    raise ValueError(f"No Dracula source patch is defined for {path}")
