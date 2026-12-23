# USB mass-storage driver

## Current implementation

The source patch adds a UHCI 1.1 controller path and USB Mass Storage Class Bulk-Only Transport driver. It discovers directly attached full-speed MSC devices, uses SCSI transparent commands, and dispatches block reads/writes through TempleOS's existing FAT32/RedSea file-system code.

The driver is wired into the kernel source and is included in the kernel built by the self-hosted QEMU workflow. It is not enough for a source-marker test to pass: the artifact is gated on real QEMU storage I/O and a second-boot read.

## Supported device boundary

- UHCI 1.1 host controller.
- Direct-attached full-speed USB MSC devices using Bulk-Only Transport and SCSI transparent commands.
- 512-byte logical sectors and MBR partition tables.
- READ CAPACITY(10), READ(10), WRITE(10), and SYNCHRONIZE CACHE(10).
- Single transfers up to 4 KiB per SCSI command.

Not currently supported: OHCI, EHCI, xHCI-only ports, USB hubs, USB Attached SCSI (UAS), GPT, 4Kn-only media, and safe hot removal. Do not unplug a mounted device.

## Manual use

After booting a kernel built from this source, run:

    USBScan;
    DrvRep;

Use the actual USB drive letter reported by DrvRep. The normal file system API can then be used. For example, run the manual write/read check:

    #include "::/Kernel/BlkDev/USBStorageTest.HC";
    USBStorageWriteTest('D');

Replace D with the actual mounted USB drive letter. After rebooting with the same device attached, run USBStorageVerifyTest('D').

FileWrite() returns a cluster identifier/success value, not a byte count. The test therefore checks that the result is nonzero and validates the actual file size and contents through FileRead().

## Automated QEMU persistence proof

GitHub Actions creates a separate FAT32 USB test disk with a unique TEMPLEOS.TEST marker and attaches it to QEMU's PIIX3 UHCI controller while booting the rebuilt ISO.

On the first boot, USBStorageAutoBootTest() writes USBTEST.TXT, reads it back, and stores USB_WRITE_READ_OK in USBTEST.RES. The runner resets QEMU without detaching the USB disk. On the second boot, the startup test must read the same payload and replace the status with USB_PERSISTENCE_OK.

After QEMU exits, the runner independently reads USBTEST.RES and USBTEST.TXT from the disk image. The self-hosted ISO artifact is uploaded only when both the first-boot readback and the second-boot persistence check pass.

The raw USB test image, QEMU logs, and screenshots are kept in the workflow workspace for debugging; they are not treated as proof until the host-side checks succeed.
