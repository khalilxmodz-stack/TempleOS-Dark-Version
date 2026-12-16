#!/usr/bin/env python3
"""Apply the project-owned USB MSC driver to the pinned TempleOS source tree."""
from __future__ import annotations

import argparse
from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    content = path.read_text()
    count = content.count(old)
    if count == 1:
        path.write_text(content.replace(old, new, 1))
    elif count == 0 and content.count(new) == 1:
        return
    else:
        raise RuntimeError(
            f"{path}: patch anchor mismatch (old={count}, new={content.count(new)})"
        )


def apply_source_patches(source: Path, driver: str) -> None:
    if not source.is_dir():
        raise RuntimeError(f"TempleOS source directory not found: {source}")

    replace_once(
        source / "Kernel/KernelA.HH",
        "#define BDF_EXT_SIZE\\t\\t0x100\\n",
        "#define BDF_EXT_SIZE\\t\\t0x100\\n"
        "#define BDF_USB_MSC\\t\\t0x200\\t// USB Mass Storage block device.\\n",
    )
    replace_once(
        source / "Kernel/KernelA.HH",
        "#define BDf_EXT_SIZE\\t\\t8\\n",
        "#define BDf_EXT_SIZE\\t\\t8\\n"
        "#define BDf_USB_MSC\\t\\t9\\n",
    )
    replace_once(
        source / "Kernel/BlkDev/MakeBlkDev.HC",
        '#include "DskATAId"\\n#include "DskBlkDev"',
        '#include "DskATAId"\\n#include "USBMassStorage"\\n#include "DskBlkDev"',
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlkDev.HC",
        "      case BDT_ATA:\\n\\tbd->max_reads=128;\\n"
        "\\tbd->max_writes=1;\\n\\tres=ATAInit(bd);\\n\\tbreak;",
        "      case BDT_ATA:\\n"
        "\\tif (bd->flags & BDF_USB_MSC) {\\n"
        "\\t  bd->max_reads=8;\\n\\t  bd->max_writes=8;\\n"
        "\\t  res=USBMSDDeviceReady(bd);\\n"
        "\\t  if (res) dv->size=bd->max_blk+1;\\n"
        "\\t} else {\\n"
        "\\t  bd->max_reads=128;\\n\\t  bd->max_writes=1;\\n"
        "\\t  res=ATAInit(bd);\\n"
        "\\t}\\n\\tbreak;",
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlkDev.HC",
        "U0 BlkDevDel(CBlkDev *bd)\\n{//Delete BlkDev\\n  DrvBlkDevDel(bd);",
        "U0 BlkDevDel(CBlkDev *bd)\\n{//Delete BlkDev\\n"
        "  USBMSDDetach(bd);\\n  DrvBlkDevDel(bd);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlk.HC",
        "\\tcase BDT_ATA:\\n\\tcase BDT_ATAPI:\\n"
        "\\t  res=ATARBlks(dv,buf,blk,cnt);\\n\\t  break;",
        "\\tcase BDT_ATA:\\n\\tcase BDT_ATAPI:\\n"
        "\\t  if (bd->flags & BDF_USB_MSC)\\n"
        "\\t    res=USBMSDRead(bd,buf,blk,cnt);\\n"
        "\\t  else\\n\\t    res=ATARBlks(dv,buf,blk,cnt);\\n\\t  break;",
    )
    replace_once(
        source / "Kernel/BlkDev/DskBlk.HC",
        "\\tcase BDT_ATA:\\n\\tcase BDT_ATAPI:\\n"
        "\\t  res=ATAWBlks(dv,buf,blk,cnt);\\n\\t  break;",
        "\\tcase BDT_ATA:\\n\\tcase BDT_ATAPI:\\n"
        "\\t  if (bd->flags & BDF_USB_MSC)\\n"
        "\\t    res=USBMSDWrite(bd,buf,blk,cnt);\\n"
        "\\t  else\\n\\t    res=ATAWBlks(dv,buf,blk,cnt);\\n\\t  break;",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "    case BDT_ATA:\\n    case BDT_ATAPI:\\n"
        "      for (i=0;i<BLKDEVS_NUM;i++) {",
        "    case BDT_ATA:\\n    case BDT_ATAPI:\\n"
        "      if (bd->flags & BDF_USB_MSC) break;\\n"
        "      for (i=0;i<BLKDEVS_NUM;i++) {",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "\\t  ATAReadBlks(bd,&mbr,0,1);",
        "\\t  if (bd->flags & BDF_USB_MSC) {\\n"
        "\\t    if (!USBMSDRead(bd,&mbr,0,1)) throw('BlkDev');\\n"
        "\\t  } else ATAReadBlks(bd,&mbr,0,1);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "\\t  ATAReadBlks(bd,&mbr,offset,1);",
        "\\t  if (bd->flags & BDF_USB_MSC) {\\n"
        "\\t    if (!USBMSDRead(bd,&mbr,offset,1)) throw('BlkDev');\\n"
        "\\t  } else ATAReadBlks(bd,&mbr,offset,1);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "\\t\\t  ATAReadBlks(bd,&br,dv->drv_offset,1);",
        "\\t\\t  if (bd->flags & BDF_USB_MSC) {\\n"
        "\\t\\t    if (!USBMSDRead(bd,&br,dv->drv_offset,1)) throw('BlkDev');\\n"
        "\\t\\t  } else ATAReadBlks(bd,&br,dv->drv_offset,1);",
    )
    replace_once(
        source / "Kernel/BlkDev/DskAddDev.HC",
        "    StreamPrint(\\"#exe {Option(OPTf_WARN_PAREN,ON);}\\");\\n"
        "    StreamDoc(kernel_cfg->add_dev);\\n"
        "    StreamPrint(\\"#exe {Option(OPTf_WARN_PAREN,ON);}\\");\\n"
        "  };\\n}\\n",
        "    StreamPrint(\\"#exe {Option(OPTf_WARN_PAREN,ON);}\\");\\n"
        "    StreamDoc(kernel_cfg->add_dev);\\n"
        "    StreamPrint(\\"#exe {Option(OPTf_WARN_PAREN,ON);}\\");\\n"
        "  };\\n"
        "  USBMassStorageInit;\\n"
        "}\\n",
    )

    driver_path = source / "Kernel/BlkDev/USBMassStorage.HC"
    driver_path.parent.mkdir(parents=True, exist_ok=True)
    if driver_path.exists() and driver_path.read_text() != driver:
        raise RuntimeError(f"{driver_path}: existing file differs from local driver")
    if not driver_path.exists():
        driver_path.write_text(driver)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("upstream/TempleOS"))
    parser.add_argument("--driver", type=Path, default=Path("patches/Kernel/BlkDev/USBMassStorage.HC"))
    args = parser.parse_args()
    apply_source_patches(args.source, args.driver.read_text())
    print("USB_MASS_STORAGE_SOURCE_PATCH_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"USB_MASS_STORAGE_PATCH_FAILED: {exc}")
