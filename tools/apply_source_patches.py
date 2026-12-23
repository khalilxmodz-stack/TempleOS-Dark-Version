#!/usr/bin/env python3
"""Apply the project-owned USB MSC driver to the pinned TempleOS source tree."""
from __future__ import annotations

import argparse
from pathlib import Path
try:
    from tools.dracula_theme import patch_theme_source_file
    from tools.runtime_patches import apply_runtime_patches
except ModuleNotFoundError:
    from dracula_theme import patch_theme_source_file
    from runtime_patches import apply_runtime_patches

NL = chr(10)
TAB = chr(9)
INDENT = TAB + "  "
INNER = TAB + "    "
SOURCE_ENCODING = "latin1"


def read_source(path: Path) -> str:
    return path.read_text(encoding=SOURCE_ENCODING)


def write_source(path: Path, content: str) -> None:
    path.write_text(content, encoding=SOURCE_ENCODING, newline="")


def replace_once(path: Path, old: str, new: str) -> None:
    content = read_source(path)
    count = content.count(old)
    new_count = content.count(new)
    if new_count == 1:
        return
    if count == 1:
        write_source(path, content.replace(old, new, 1))
    else:
        raise RuntimeError(
            f"{path}: patch anchor mismatch (old={count}, new={new_count})"
        )


def apply_source_patches(source: Path, driver: str, persistence_test: str | None = None,
                         syntax_source: str | None = None) -> None:
    if not source.is_dir():
        raise RuntimeError(f"TempleOS source directory not found: {source}")

    # Patch available source files as well as the boot image so the source
    # archive and the next self-hosted build use the same Dracula defaults.
    theme_paths = (
        "HomeSys.HC",
        "Adam/Gr/GrPalette.HC",
        "Adam/DolDoc/DocNew.HC",
        "Adam/WallPaper.HC",
        "Adam/Menu.HC",
        "Kernel/KTask.HC",
    )
    for relative_path in theme_paths:
        theme_path = source / relative_path
        if theme_path.is_file():
            original = read_source(theme_path).encode(SOURCE_ENCODING)
            patched = patch_theme_source_file(relative_path, original)
            if patched != original:
                write_source(theme_path, patched.decode(SOURCE_ENCODING))


    replace_once(
        source / "Kernel/KernelA.HH",
        "#define BDF_EXT_SIZE" + TAB*2 + "0x100" + NL,
        "#define BDF_EXT_SIZE" + TAB*2 + "0x100" + NL
        + "#define BDF_USB_MSC" + TAB*2 + "0x200" + TAB
        + "// USB Mass Storage block device." + NL,
    )
    replace_once(
        source / "Kernel/KernelA.HH",
        "#define BDf_EXT_SIZE" + TAB*2 + "8" + NL,
        "#define BDf_EXT_SIZE" + TAB*2 + "8" + NL
        + "#define BDf_USB_MSC" + TAB*2 + "9" + NL,
    )
    replace_once(
        source / "Kernel/BlkDev/MakeBlkDev.HC",
        '#include "DskATAId"' + NL + '#include "DskBlkDev"',
        '#include "DskATAId"' + NL
        + '#include "USBMassStorage"' + NL
        + '#include "DskBlkDev"',
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlkDev.HC",
        "      case BDT_ATA:" + NL + TAB + "bd->max_reads=128;" + NL
        + TAB + "bd->max_writes=1;" + NL
        + TAB + "res=ATAInit(bd);" + NL + TAB + "break;",
        "      case BDT_ATA:" + NL
        + TAB + "if (bd->flags & BDF_USB_MSC) {" + NL
        + TAB*2 + "bd->max_reads=8;" + NL
        + TAB*2 + "bd->max_writes=8;" + NL
        + TAB*2 + "res=USBMSDDeviceReady(bd);" + NL
        + TAB*2 + "if (res) dv->size=bd->max_blk+1;" + NL
        + TAB + "} else {" + NL
        + TAB*2 + "bd->max_reads=128;" + NL
        + TAB*2 + "bd->max_writes=1;" + NL
        + TAB*2 + "res=ATAInit(bd);" + NL
        + TAB + "}" + NL + TAB + "break;",
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlkDev.HC",
        "U0 BlkDevDel(CBlkDev *bd)" + NL
        + "{//Delete BlkDev" + NL
        + "  DrvBlkDevDel(bd);",
        "U0 BlkDevDel(CBlkDev *bd)" + NL
        + "{//Delete BlkDev" + NL
        + "  USBMSDDetach(bd);" + NL
        + "  DrvBlkDevDel(bd);",
    )

    read_old = (
        TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
        + INDENT + "res=ATARBlks(dv,buf,blk,cnt);" + NL
        + INDENT + "break;"
    )
    read_new = (
        TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
        + INDENT + "if (bd->flags & BDF_USB_MSC)" + NL
        + INNER + "res=USBMSDRead(bd,buf,blk,cnt);" + NL
        + INDENT + "else" + NL
        + INNER + "res=ATARBlks(dv,buf,blk,cnt);" + NL
        + INDENT + "break;"
    )
    replace_once(source / "Kernel/BlkDev/DskBlk.HC",read_old,read_new)

    write_old = (
        TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
        + INDENT + "res=ATAWBlks(dv,buf,blk,cnt);" + NL
        + INDENT + "break;"
    )
    write_new = (
        TAB + "case BDT_ATA:" + NL + TAB + "case BDT_ATAPI:" + NL
        + INDENT + "if (bd->flags & BDF_USB_MSC)" + NL
        + INNER + "res=USBMSDWrite(bd,buf,blk,cnt);" + NL
        + INDENT + "else" + NL
        + INNER + "res=ATAWBlks(dv,buf,blk,cnt);" + NL
        + INDENT + "break;"
    )
    replace_once(source / "Kernel/BlkDev/DskBlk.HC",write_old,write_new)

    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "    case BDT_ATA:" + NL + "    case BDT_ATAPI:" + NL
        + "      for (i=0;i<BLKDEVS_NUM;i++) {",
        "    case BDT_ATA:" + NL + "    case BDT_ATAPI:" + NL
        + "      if (bd->flags & BDF_USB_MSC) break;" + NL
        + "      for (i=0;i<BLKDEVS_NUM;i++) {",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        TAB + "  ATAReadBlks(bd,&mbr,0,1);",
        TAB + "  if (bd->flags & BDF_USB_MSC) {" + NL
        + TAB*2 + "    if (!USBMSDRead(bd,&mbr,0,1)) throw('BlkDev');" + NL
        + TAB + "  } else ATAReadBlks(bd,&mbr,0,1);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        TAB + "  ATAReadBlks(bd,&mbr,offset,1);",
        TAB + "  if (bd->flags & BDF_USB_MSC) {" + NL
        + TAB*2 + "    if (!USBMSDRead(bd,&mbr,offset,1)) throw('BlkDev');" + NL
        + TAB + "  } else ATAReadBlks(bd,&mbr,offset,1);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        TAB*2 + "  ATAReadBlks(bd,&br,dv->drv_offset,1);",
        TAB*2 + "  if (bd->flags & BDF_USB_MSC) {" + NL
        + TAB*3 + "    if (!USBMSDRead(bd,&br,dv->drv_offset,1)) throw('BlkDev');" + NL
        + TAB*2 + "  } else ATAReadBlks(bd,&br,dv->drv_offset,1);",
    )

    old = (
        '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,OFF);}");' + NL
        + "    StreamDoc(kernel_cfg->add_dev);" + NL
        + '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,ON);}");' + NL
        + "  };" + NL + "}"
    )
    new = (
        '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,OFF);}");' + NL
        + "    StreamDoc(kernel_cfg->add_dev);" + NL
        + '    StreamPrint("#exe {Option(OPTf_WARN_PAREN,ON);}");' + NL
        + "  };" + NL
        + "  USBMassStorageInit;" + NL
        + "}"
    )
    replace_once(source / "Kernel/BlkDev/DskAddDev.HC",old,new)

    driver_path = source / "Kernel/BlkDev/USBMassStorage.HC"
    driver_path.parent.mkdir(parents=True, exist_ok=True)
    if driver_path.exists() and read_source(driver_path) != driver:
        raise RuntimeError(f"{driver_path}: existing file differs from local driver")
    if not driver_path.exists():
        write_source(driver_path, driver)

    if persistence_test is not None:
        test_path = source / "Kernel/BlkDev/USBStorageTest.HC"
        if test_path.exists() and read_source(test_path) != persistence_test:
            raise RuntimeError(f"{test_path}: existing file differs from local persistence test")
        if not test_path.exists():
            write_source(test_path, persistence_test)

    if syntax_source is not None:
        apply_runtime_patches(source, syntax_source)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("upstream/TempleOS"))
    parser.add_argument("--driver", type=Path, default=Path("patches/Kernel/BlkDev/USBMassStorage.HC"))
    parser.add_argument("--persistence-test", type=Path, default=Path("patches/USBStorageTest.HC"))
    parser.add_argument("--syntax", type=Path, default=Path("patches/Kernel/EdLiteSyntax.HC"))
    args = parser.parse_args()
    apply_source_patches(args.source, args.driver.read_text(encoding="ascii"),
                         args.persistence_test.read_text(encoding="ascii"),
                         args.syntax.read_text(encoding="latin1"))
    print("USB_AND_KERNEL_RUNTIME_PATCHES_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"USB_MASS_STORAGE_PATCH_FAILED: {exc}")
