# USB mass-storage driver

## Current milestone

The repository now carries a source-level UHCI 1.1 + USB Mass-Storage Class Bulk-Only Transport driver. The patcher wires it into TempleOS block I/O and the patched source is included in the source artifact.

**This driver is not yet active in the downloadable TempleOS-Dark.img.** The current image pipeline changes the palette inside a prebuilt kernel; it does not compile HolyC. In that image, session writes still go to the RAM disk and are not persistent.

## Implemented in the source patch

- PCI class scan for UHCI controllers (0x0C0300) and two root ports per controller.
- DMA frame list aligned to 4 KiB, queue head, transfer descriptors, and control/bulk transfers. The DMA allocator reserves 64 TempleOS pages (512 bytes each) while retaining the CMemBlk allocation header.
- USB device/configuration descriptor enumeration and endpoint selection.
- MSC SCSI-transparent interface with Bulk-Only Transport CBW/CSW validation.
- SCSI INQUIRY, READ CAPACITY(10), READ(10), WRITE(10), and SYNCHRONIZE CACHE(10).
- Dispatch through TempleOS BlkRead / BlkWrite, preserving the existing RedSea/FAT32 filesystem code and ATA path.
- A cache synchronization command after writes; failure is returned as a write error rather than reported as durable success.

## Initial support boundary

This first driver is intentionally narrow: UHCI 1.1 controllers; direct-attached full-speed USB MSC devices using Bulk-Only Transport and SCSI transparent commands; 512-byte logical sectors, READ CAPACITY(10), and MBR partition tables; transfers up to 4 KiB per SCSI command, including eight-byte full-speed bulk max-packet devices.

It does not support OHCI, EHCI, xHCI-only controllers, USB hubs, USB Attached SCSI (UAS), GPT, 4Kn-only media, or safe removal while mounted. High-speed-only USB ports will not be detected by this UHCI path. Use a single-partition MBR USB stick formatted with FAT32 or RedSea. Devices with unsupported partitions may be ignored, and do not unplug the stick while mounted.

## Use after the patched kernel is built

At boot, TempleOS scans UHCI root ports and attempts to mount supported USB disks. To rescan after plugging a device into an unused port, run:

    USBScan;
    DrvRep;

Use the drive letter shown by `DrvRep` with normal file operations. For example, after replacing `D:` with the mounted USB drive letter, `FileWrite("D:/USBTEST.TXT",buffer,size);` writes through TempleOS's existing filesystem layer. Do not remove the device while it is mounted. This rescan path is not a substitute for safe hot-removal support.

## File-level persistence check

The source package installs `USBStorageTest.HC` under `::/Kernel/BlkDev/`. After the patched kernel is compiled and the USB disk has been mounted, run `DrvRep;` and identify the test stick's actual drive letter. Do not assume it is always `D:`. Load that file and run the write/read check using the reported letter:

    #include "::/Kernel/BlkDev/USBStorageTest.HC";
    USBStorageWriteTest('D');

Then reboot or power-cycle the QEMU guest while leaving the test USB attached. After startup, run `DrvRep;`, confirm that the same test stick has mounted again, and run:

    USBStorageVerifyTest('D');

Replace `D` with the actual drive letter. The second command verifies the file contents from the newly booted session. This test is not run by current CI because the downloadable image still uses the upstream prebuilt kernel. A source-patch test or a QEMU boot smoke test is not proof of USB enumeration, sector writes, cache flushes, or persistence across reboot. Keep the feature marked experimental until this two-boot test passes against the rebuilt image.

## Apply and verify the source patch

    python3 tools/apply_source_patches.py --source upstream/TempleOS
    python3 tools/verify_usb_source.py --source upstream/TempleOS
    python3 -m unittest discover -s tests -v

GitHub Actions runs these source checks and archives the patched TempleOS tree. Its existing QEMU smoke test still boots the previous prebuilt, palette-only image; it does not execute this driver yet.

## Required next build milestone

The project must complete a self-hosted in-guest TempleOS kernel build, package the newly compiled kernel in a fresh USB image, then run QEMU tests that attach a separate writable USB disk, enumerate it, create and read back a file, power-cycle the VM, and verify that the file is still present. Only after those tests pass can the downloadable image be called USB-persistent.
