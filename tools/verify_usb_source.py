#!/usr/bin/env python3
"""Static checks for the project-owned TempleOS USB MSC source integration."""
from __future__ import annotations

import argparse
from pathlib import Path


REQUIRED = {
    "Kernel/BlkDev/USBMassStorage.HC": (
        "USBHCInit", "USBHCPortReset", "USBMSDEnumerate",
        "USB_MSC_CBW_SIGNATURE", "USB_MSC_CSW_SIGNATURE",
        "USB_SCSI_TEST_UNIT_READY", "USB_SCSI_REQUEST_SENSE",
        "USB_SCSI_INQUIRY", "USB_SCSI_READ_CAPACITY_10",
        "USB_SCSI_READ_10", "USB_SCSI_WRITE_10",
        "USB_SCSI_SYNCHRONIZE_CACHE_10", "USBMSDRead", "USBMSDWrite",
        "MemPagAlloc(64)", "USB_MSD_MAX_TD                 520",
        "public U0 USBScan()",
    ),
    "Kernel/KernelA.HH": (
        "BDF_USB_MSC", "BDf_USB_MSC", "RWF_COLOR",
        "smooth_x,smooth_y", "smooth_timestamp",
    ),
    "Kernel/BlkDev/MakeBlkDev.HC": ('#include "USBMassStorage"'),
    "Kernel/BlkDev/DskBlkDev.HC": ("USBMSDDeviceReady", "USBMSDDetach"),
    "Kernel/BlkDev/DskBlk.HC": ("USBMSDRead", "USBMSDWrite"),
    "Kernel/BlkDev/USBStorageTest.HC": (
        "USBStorageWriteTest", "USBStorageVerifyTest", "USBStorageAutoBootTest",
        "TEMPLEOS.TEST", "USB_WRITE_READ_OK", "USB_PERSISTENCE_OK",
        "FileWrite", "FileRead", "MemCmp",
    ),
    "HomeSys.HC": ('#include "/Kernel/BlkDev/USBStorageTest.HC"', "USBStorageAutoBootTest;"),
    "Kernel/BlkDev/DskAddDev.HC": ("USBMassStorageInit", "BDF_USB_MSC"),
    "Kernel/EdLiteSyntax.HC": (
        "EdLiteLexStateUpdate", "EdLiteRenderLine",
        "EDLITE_COLOR_COMMENT", "EDLITE_COLOR_NUMBER",
    ),
    "Kernel/EdLite.HC": ('#include "EdLiteSyntax"', "RWF_COLOR", "EdLiteRenderLine"),
    "Kernel/Display.HC": ("text.raw_flags&RWF_COLOR", "Fs->text_attr"),
    "Kernel/SerialDev/Mouse.HC": ("MsSmoothUpdate", "ms.target.x", "alpha=dt*18.0"),
    "Adam/Win.HC": ("MsSmoothUpdate;",),
}


def verify(source: Path) -> None:
    missing = []
    for relative, markers in REQUIRED.items():
        path = source / relative
        if not path.is_file():
            missing.append(f"{relative}: missing file")
            continue
        content = path.read_text(errors="replace")
        for marker in markers:
            if marker not in content:
                missing.append(f"{relative}: missing marker {marker!r}")
    if missing:
        raise RuntimeError("USB source integration incomplete:\n- " + "\n- ".join(missing))

    block = (source / "Kernel/BlkDev/USBMassStorage.HC").read_text(errors="replace")
    if "0x0C0300" not in block:
        raise RuntimeError("UHCI PCI class scan marker is missing")
    if "USB_MSC_SUBCLASS_SCSI" not in block or "USB_MSC_PROTOCOL_BULK_ONLY" not in block:
        raise RuntimeError("USB MSC SCSI/Bulk-Only interface match is missing")
    if "USB_MSD_SECTOR_SIZE            512" not in block:
        raise RuntimeError("512-byte logical-sector restriction is missing")
    for marker in (
        "#define UHCI_CMD_CONFIGURE             0x0040",
        "#define UHCI_STS_HALTED                0x0020",
        "#define UHCI_STS_W1C                   0x001F",
        "#define UHCI_PORT_CHANGE_BITS          0x000A",
        "(hc->dma_mem+sizeof(CMemBlk)+0xFFF)&~0xFFF",
    ):
        if marker not in block:
            raise RuntimeError(f"UHCI hardware/DMA marker is missing: {marker}")
    print("USB_MASS_STORAGE_SOURCE_OK")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("upstream/TempleOS"))
    args = parser.parse_args()
    verify(args.source)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"USB_SOURCE_VERIFY_FAILED: {exc}")
