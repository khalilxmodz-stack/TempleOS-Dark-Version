#!/usr/bin/env python3
"""Patch the vanilla TempleOS USB RAM-disk image with the Dark Edition palette.

The USB image is a raw, bootable disk image. Its outer RedSea filesystem contains
the original TempleOS RedSea ISO surrounded by loader markers. This script edits
only the source palette file inside that embedded ISO and preserves both image
sizes and the USB loader.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import struct
import sys
from pathlib import Path
from typing import Iterator

BLOCK = 512
PREFIX = b"BASESTARTBASESTART"
SUFFIX = b"ISOENDISOENDISOEND"
EXPECTED_ISO_SIZE = 17_350_656
EXPECTED_ISO_MD5 = "2facf5d7cfa08de4c47aede4a64cfb44"
PALETTE_PATHS = (
    "Adam/Gr/GrPalette.HC.Z",
    "Adam/Gr/GrPalette.HC",
)

# RGB values for TempleOS palette indices 0..15.
# Preserve the original BLACK-background / WHITE-foreground roles:
# index 0 stays charcoal, while index 15 must remain a bright text color.
DARK_PALETTE_OVERRIDES = {
    # Visual Studio Dark-inspired accents, preserving TempleOS's 16-color indices.
    0: "0x1E1E1E1E1E1E",  # BLACK slot: dark desktop/terminal background
    1: "0x56569C9CD6D6",  # blue
    2: "0x6A6A99995555",  # green
    3: "0x4E4EC9C9B0B0",  # teal
    4: "0xCECE91917878",  # warm string orange
    5: "0xC5C58686C0C0",  # purple
    6: "0xDCDCDCDCAAAA",  # yellow
    7: "0xD4D4D4D4D4D4",  # primary foreground
    8: "0xA0A0A0A0A0A0",  # muted foreground; retains readable contrast
    9: "0x9C9CDCDCFEFE",  # light blue
    10: "0xB5B5CECEA8A8", # pale green
    11: "0x4F4FC1C1FFFF", # bright cyan
    12: "0xF4F447474747", # error red
    13: "0xD7D7BABA7D7D", # warm yellow
    14: "0xB2B26767E6E6", # accent purple
    15: "0xE8E8E8E8E8E8", # WHITE slot: readable default text foreground
}




def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def redsea_layout(data: bytes) -> tuple[int, int]:
    """Return (volume-start sector, root cluster) for a RedSea volume."""
    for offset in range(0, len(data) - BLOCK + 1, BLOCK):
        if data[offset + 3] == 0x88 and data[offset + 510:offset + 512] == b"\x55\xAA":
            drive_offset, _sectors, root, _bitmap = struct.unpack_from("<qqqq", data, offset + 8)
            # Both root and child clusters are relative to the RedSea volume.
            volume_start_sector = offset // BLOCK - drive_offset
            if (volume_start_sector >= 0 and root > 0
                    and (volume_start_sector + root) * BLOCK < len(data)):
                return volume_start_sector, root
    raise ValueError("No valid RedSea boot block found in the image")


def redsea_entries(data: bytes, cluster: int, base_sector: int = 0):
    """Yield (attributes, name, cluster, size) for one RedSea directory."""
    offset = (base_sector + cluster) * BLOCK
    if offset + 64 > len(data):
        raise ValueError(f"Directory cluster {cluster} is outside the image")
    _attr, _name, _cluster, directory_size = struct.unpack_from("<H38sqq", data, offset)
    if directory_size < 64 or offset + directory_size > len(data):
        raise ValueError(f"Invalid RedSea directory size at cluster {cluster}: {directory_size}")
    for pos in range(offset, offset + directory_size, 64):
        attr, raw_name, file_cluster, size = struct.unpack_from("<H38sqq", data, pos)
        name = raw_name.split(b"\0", 1)[0].decode("latin1").strip()
        if name:
            yield attr, name, file_cluster, size


def redsea_walk(data: bytes, cluster: int, prefix: str = "", base_sector: int = 0,
                visited: set[int] | None = None) -> Iterator[tuple[str, int, int, int]]:
    """Yield RedSea files as (path, cluster, size, attributes)."""
    if visited is None:
        visited = set()
    if cluster in visited:
        return
    visited.add(cluster)
    for attr, name, child_cluster, size in redsea_entries(data, cluster, base_sector):
        if name in (".", "..") or child_cluster == cluster:
            continue
        path = f"{prefix}{name}"
        if attr & 0x10:
            yield from redsea_walk(data, child_cluster, path + "/", base_sector, visited)
        else:
            yield path, child_cluster, size, attr



def redsea_set_file_size(data: bytearray, base_sector: int, root_cluster: int,
                         wanted_path: str, new_size: int) -> None:
    """Update a file's RedSea directory size without changing its allocated clusters."""
    matches: list[int] = []
    visited: set[int] = set()

    def scan(cluster: int, prefix: str = ""):
        if cluster in visited:
            return
        visited.add(cluster)
        directory_offset = (base_sector + cluster) * BLOCK
        if directory_offset + 64 > len(data):
            raise ValueError(f"Directory cluster {cluster} is outside the image")
        _attr, _name, _cluster, directory_size = struct.unpack_from(
            "<H38sqq", data, directory_offset
        )
        if directory_size < 64 or directory_offset + directory_size > len(data):
            raise ValueError(
                f"Invalid RedSea directory size at cluster {cluster}: {directory_size}"
            )
        for pos in range(directory_offset, directory_offset + directory_size, 64):
            attr, raw_name, child_cluster, _size = struct.unpack_from(
                "<H38sqq", data, pos
            )
            name = raw_name.split(b"\0", 1)[0].decode("latin1").strip()
            if not name or name in (".", ".."):
                continue
            path = f"{prefix}{name}"
            if attr & 0x10:
                scan(child_cluster, path + "/")
            elif path.casefold() == wanted_path.casefold():
                matches.append(pos)

    scan(root_cluster)
    if len(matches) != 1:
        raise ValueError(
            f"Expected one RedSea entry for {wanted_path!r}, found {len(matches)}"
        )
    # CDirEntry layout: attr(2), name(38), cluster(8), size(8).
    struct.pack_into("<q", data, matches[0] + 48, new_size)


def find_single_file(data: bytes, wanted: str):
    base_sector, root = redsea_layout(data)
    matches = [entry for entry in redsea_walk(data, root, base_sector=base_sector)
               if entry[0].casefold() == wanted.casefold()]
    if len(matches) != 1:
        found = [entry[0] for entry in redsea_walk(data, root, base_sector=base_sector)
                 if wanted.casefold() in entry[0].casefold()]
        raise ValueError(
            f"Expected one {wanted!r} file, found {len(matches)}; nearby entries: {found[:20]}"
        )
    return matches[0]


def arc_expand(archive: bytes) -> bytes:
    """Expand TempleOS CArcCompress (LZW) archives, including CT_NONE."""
    if len(archive) < 17:
        raise ValueError("TempleOS archive header is truncated")
    compressed_size, expanded_size, compression_type = struct.unpack_from("<qqB", archive, 0)
    if not (17 <= compressed_size <= len(archive)):
        raise ValueError(f"Invalid TempleOS archive compressed_size={compressed_size}")
    if expanded_size < 0 or expanded_size > 4 * 1024 * 1024:
        raise ValueError(f"Unexpected palette source size: {expanded_size}")
    if compression_type == 1:
        result = archive[17:17 + expanded_size]
        if len(result) != expanded_size:
            raise ValueError("Uncompressed TempleOS archive is truncated")
        return result
    if compression_type not in (2, 3):
        raise ValueError(f"Unsupported TempleOS compression type: {compression_type}")

    max_bits = 12
    table_size = 1 << max_bits
    base = [0] * table_size
    chars = [0] * table_size
    next_link = [None] * (2 * table_size)
    min_bits = 7 if compression_type == 2 else 8
    min_entry = 1 << min_bits
    state = {
        "free_idx": min_entry,
        "nbits": min_bits + 1,
        "current": None,
        "next": None,
        "current_bits": 0,
        "used": True,
    }
    state["limit"] = 1 << state["nbits"]

    def get_entry():
        if not state["used"]:
            return
        index = state["free_idx"]
        state["used"] = False
        state["current"] = state["next"]
        state["current_bits"] = state["nbits"]
        if state["nbits"] < max_bits:
            state["next"] = index
            index += 1
            if index == state["limit"]:
                state["nbits"] += 1
                state["limit"] = 1 << state["nbits"]
        else:
            while True:
                index += 1
                if index == state["limit"]:
                    index = min_entry
                if next_link[table_size + index] is None:
                    break
            state["next"] = index
            link = table_size + base[index]
            while link is not None:
                if next_link[link] == index:
                    next_link[link] = next_link[index]
                    break
                link = next_link[link]
        state["free_idx"] = index

    get_entry()
    state["used"] = True
    packed = int.from_bytes(archive[:compressed_size] + b"\0" * 4, "little")

    def field(position: int, width: int) -> int:
        return (packed >> position) & ((1 << width) - 1)

    bit_position = 17 * 8
    source_bits = compressed_size * 8
    result = bytearray()
    last_code = field(bit_position, state["nbits"])
    bit_position += state["nbits"]
    result.append(last_code)
    get_entry()
    last_char = last_code

    while len(result) < expanded_size and bit_position + state["nbits"] <= source_bits:
        code = field(bit_position, state["nbits"])
        bit_position += state["nbits"]
        stack = []
        if state["current"] == code:
            stack.append(last_char)
            walk_code = last_code
        else:
            walk_code = code
        while walk_code >= min_entry:
            stack.append(chars[walk_code])
            walk_code = base[walk_code]
        stack.append(walk_code)
        last_char = walk_code

        state["used"] = True
        entry = state["current"]
        base[entry] = last_code
        chars[entry] = last_char
        next_link[entry] = next_link[table_size + last_code]
        next_link[table_size + last_code] = entry
        get_entry()
        result.extend(reversed(stack))
        last_code = code

    if len(result) < expanded_size:
        raise ValueError(
            f"TempleOS archive expanded to {len(result)} bytes, expected {expanded_size}"
        )
    return bytes(result[:expanded_size])


def arc_compress(source: bytes) -> bytes:
    """Port the TempleOS ArcCompress encoder for 7-bit and 8-bit source text."""
    if not source:
        raise ValueError("Cannot compress an empty TempleOS source file")
    min_bits = 7 if all(byte < 0x80 for byte in source) else 8
    min_entry = 1 << min_bits
    bits_in_use = min_bits + 1
    free_limit = 1 << bits_in_use
    current_entry = min_entry
    next_entry = min_entry + 1
    free_index = min_entry + 2
    current_bits = bits_in_use

    pair_to_code: dict[tuple[int, int], int] = {}
    code_to_pair: dict[int, tuple[int, int]] = {}
    buckets: dict[int, list[int]] = {}
    packed = bytearray()
    bit_buffer = 0
    bit_count = 0

    def write_code(code: int, width: int):
        nonlocal bit_buffer, bit_count
        bit_buffer |= (code & ((1 << width) - 1)) << bit_count
        bit_count += width
        while bit_count >= 8:
            packed.append(bit_buffer & 0xFF)
            bit_buffer >>= 8
            bit_count -= 8

    def advance_entry():
        nonlocal current_entry, next_entry, free_index
        nonlocal bits_in_use, free_limit, current_bits
        current_entry = next_entry
        current_bits = bits_in_use
        if bits_in_use < 12:
            next_entry = free_index
            free_index += 1
            if free_index == free_limit:
                bits_in_use += 1
                free_limit = 1 << bits_in_use
        else:
            candidate = free_index
            while True:
                candidate += 1
                if candidate == free_limit:
                    candidate = min_entry
                if not buckets.get(candidate):
                    break
            next_entry = candidate
            free_index = candidate
            old_pair = code_to_pair.pop(candidate, None)
            if old_pair is not None:
                pair_to_code.pop(old_pair, None)
                old_base, _old_char = old_pair
                chain = buckets.get(old_base, [])
                if candidate in chain:
                    chain.remove(candidate)
                if not chain:
                    buckets.pop(old_base, None)

    base_code = source[0]
    for char in source[1:]:
        pair = (base_code, char)
        known = pair_to_code.get(pair)
        if known is not None:
            base_code = known
            continue
        write_code(base_code, current_bits)
        pair_to_code[pair] = current_entry
        code_to_pair[current_entry] = pair
        buckets.setdefault(base_code, []).append(current_entry)
        advance_entry()
        base_code = char

    # ArcFinishCompression writes with next_bits_in_use, not current_bits_in_use.
    write_code(base_code, bits_in_use)
    if bit_count:
        packed.append(bit_buffer & 0xFF)

    compression_type = 2 if min_bits == 7 else 3
    compressed_size = 17 + len(packed)
    archive = struct.pack("<qqB", compressed_size, len(source), compression_type) + bytes(packed)

    # Match TempleOS behavior: use a raw archive if LZW does not save space.
    if len(archive) >= len(source) + 17:
        archive = struct.pack("<qqB", len(source) + 17, len(source), 1) + source
    return archive


def theme_source(source: bytes) -> bytes:
    """Patch the default background color without changing the source layout."""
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

    # Apply replacements from right to left so all original whitespace,
    # commas, comments, and line breaks remain byte-for-byte unchanged.
    for index, replacement in sorted(DARK_PALETTE_OVERRIDES.items(), reverse=True):
        old = values[index]
        initializer = initializer[:old.start()] + replacement + initializer[old.end():]

    updated = text[:match.start()] + initializer + text[match.end():]
    if (updated == text
            or any(value.encode("ascii") not in updated.encode("latin1")
                   for value in DARK_PALETTE_OVERRIDES.values())):
        raise ValueError("Complete dark palette substitutions were not applied")
    return updated.encode("latin1")

def patch_usb_image(base_path: Path, output_path: Path) -> dict:
    image = bytearray(base_path.read_bytes())
    original_size = len(image)
    outer_base, outer_root = redsea_layout(image)
    outer_files = list(redsea_walk(image, outer_root, base_sector=outer_base))
    wrapper_matches = [
        entry for entry in outer_files
        if "templeos.iso" in entry[0].casefold()
    ]
    if len(wrapper_matches) != 1:
        raise ValueError(
            "Could not identify the single embedded TempleOS ISO file in the USB image; "
            f"matches={[(e[0], e[2]) for e in wrapper_matches]}"
        )

    wrapper_path, wrapper_cluster, wrapper_size, _wrapper_attr = wrapper_matches[0]
    wrapper_offset = (outer_base + wrapper_cluster) * BLOCK
    if wrapper_size <= 0 or wrapper_offset + wrapper_size > len(image):
        raise ValueError("Embedded TempleOS ISO file points outside the USB image")
    wrapper_data = bytes(image[wrapper_offset:wrapper_offset + wrapper_size])
    prefix_pos = wrapper_data.find(PREFIX)
    if prefix_pos < 0:
        raise ValueError("RAM-disk loader prefix marker was not found")
    iso_start_in_wrapper = prefix_pos + len(PREFIX)
    suffix_pos = wrapper_data.find(SUFFIX, iso_start_in_wrapper)
    if suffix_pos < 0:
        raise ValueError("RAM-disk loader suffix marker was not found")
    embedded_size = suffix_pos - iso_start_in_wrapper
    if embedded_size != EXPECTED_ISO_SIZE:
        raise ValueError(
            f"Embedded TempleOS ISO size is {embedded_size}, expected {EXPECTED_ISO_SIZE}"
        )
    inner_iso = bytearray(wrapper_data[iso_start_in_wrapper:suffix_pos])
    if hashlib.md5(inner_iso).hexdigest() != EXPECTED_ISO_MD5:
        raise ValueError("Embedded payload is not the expected vanilla TempleOS ISO")

    palette_entry = None
    inner_base, inner_root = redsea_layout(inner_iso)
    for entry in redsea_walk(inner_iso, inner_root, base_sector=inner_base):
        if entry[0].casefold() in {p.casefold() for p in PALETTE_PATHS}:
            palette_entry = entry
            break
    if palette_entry is None:
        raise ValueError("Adam/Gr/GrPalette.HC(.Z) was not found in the embedded ISO")

    palette_path, palette_cluster, palette_size, _palette_attr = palette_entry
    palette_offset = (inner_base + palette_cluster) * BLOCK
    if palette_size <= 0 or palette_offset + palette_size > len(inner_iso):
        raise ValueError("Palette file points outside the embedded TempleOS ISO")
    stored_archive = bytes(inner_iso[palette_offset:palette_offset + palette_size])
    source = arc_expand(stored_archive) if palette_path.casefold().endswith(".z") else stored_archive
    modified_source = theme_source(source)
    if palette_path.casefold().endswith(".z"):
        replacement_file = arc_compress(modified_source)
        # Prove the host-side encoder and decoder agree before writing the image.
        if arc_expand(replacement_file) != modified_source:
            raise ValueError("TempleOS LZW round-trip verification failed")
    else:
        replacement_file = modified_source

    # RedSea files are contiguous. The directory size is the logical byte
    # length, while the allocation reserves whole 512-byte sectors. Use the
    # unused tail of the already allocated final sector when the compressed
    # archive grows by a few bytes; do not borrow a neighboring file's blocks.
    allocated_bytes = ((palette_size + BLOCK - 1) // BLOCK) * BLOCK
    if len(replacement_file) > allocated_bytes:
        raise ValueError(
            f"Dark palette archive needs {len(replacement_file)} bytes but its "
            f"allocated RedSea sectors hold only {allocated_bytes} bytes"
        )
    inner_iso[palette_offset:palette_offset + allocated_bytes] = (
        replacement_file + b"\0" * (allocated_bytes - len(replacement_file))
    )
    if len(replacement_file) != palette_size:
        redsea_set_file_size(
            inner_iso, inner_base, inner_root, palette_path, len(replacement_file)
        )

    # Verify the edited source can be found and expanded again from the patched ISO.
    check_base, check_root = redsea_layout(inner_iso)
    check = [
        entry for entry in redsea_walk(inner_iso, check_root, base_sector=check_base)
        if entry[0].casefold() == palette_path.casefold()
    ]
    if len(check) != 1:
        raise ValueError("Patched palette file disappeared from the RedSea directory tree")
    _path, check_cluster, check_size, _attr = check[0]
    check_offset = (check_base + check_cluster) * BLOCK
    check_bytes = bytes(inner_iso[check_offset:check_offset + check_size])
    check_source = arc_expand(check_bytes) if palette_path.casefold().endswith(".z") else check_bytes
    if (check_source != modified_source
            or any(value.encode("ascii") not in check_source
                   for value in DARK_PALETTE_OVERRIDES.values())):
        raise ValueError("Patched dark palette verification failed")

    # Replace only the original ISO payload; loader markers and outer image stay intact.
    absolute_iso_start = wrapper_offset + iso_start_in_wrapper
    image[absolute_iso_start:absolute_iso_start + embedded_size] = inner_iso
    if len(image) != original_size:
        raise ValueError("USB image size changed unexpectedly")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(image)
    return {
        "output": str(output_path),
        "image_bytes": len(image),
        "image_sha256": sha256(image),
        "wrapper_file": wrapper_path,
        "embedded_iso_bytes": embedded_size,
        "palette_file": palette_path,
        "palette_old_bytes": palette_size,
        "palette_new_bytes": len(replacement_file),
        "palette_allocated_bytes": allocated_bytes,
        "palette_sha256": sha256(modified_source),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True, help="Vanilla TempleOS_USB.img")
    parser.add_argument("--output", type=Path, required=True, help="Output raw .img path")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".img":
        parser.error("Output must have the .img extension")
    report = patch_usb_image(args.base, args.output)
    for key, value in report.items():
        print(f"{key}: {value}")
    print("BUILD_IMAGE_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"BUILD_IMAGE_FAILED: {exc}", file=sys.stderr)
        raise
