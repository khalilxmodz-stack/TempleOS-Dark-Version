# TempleOS Dark Edition

A dark-gray theme edition of TempleOS. The project keeps the original TempleOS behavior and changes only the system's standard 16-color palette.

## Theme

The 16-color palette is inspired by Visual Studio Dark. The original TempleOS `BLACK` background slot (index 0) is charcoal, while the `WHITE` foreground slot (index 15) is now near-white. Blue, cyan, teal, green, purple, orange, yellow, red, and muted-gray accents are tuned for legibility on the dark background. The test suite checks a minimum 4.5:1 contrast ratio for every foreground/syntax color against index 0.

The palette is applied to the original `Adam/Gr/GrPalette.HC` source inside the embedded TempleOS image. Existing DolDoc/HolyC token colors inherit the revised palette. The low-level `EdLite` plain-text editor remains un-tokenized; this image-patching pipeline does not rebuild the editor or add a new lexer. Hard-coded RGB graphics and image assets that bypass the 16-color palette are not recolored by this change.

## Download the bootable USB image

The build produces **`TempleOS-Dark.img`**, a raw USB disk image. It does not produce an ISO.

1. Open the repository's **Actions** tab.
2. Open the latest successful **Build TempleOS Dark USB image** run.
3. Download the **TempleOS-Dark-Edition-IMG** artifact and extract `TempleOS-Dark.img`.
4. Write the `.img` to a USB drive with balenaEtcher, Raspberry Pi Imager, or Rufus in DD mode. Writing the image erases the selected USB drive.

The image is based on the vanilla TempleOS USB RAM-disk loader. The operating system runs from RAM; changes made during a live session are not automatically saved to the USB drive. The upstream kernel tree has ATA/ATAPI storage support but no USB host-controller or USB Mass-Storage driver, so booting from a USB stick does not make that stick writable from inside TempleOS. Persistent USB saving is **not implemented yet**; do not rely on files created in a live session surviving reboot.

## Upstream TempleOS source

The exact upstream source snapshot is pinned as a Git submodule at `upstream/TempleOS`:
`cia-foundation/TempleOS@c26482bb6ad3f80106d28504ec5db3c6a360732c`. The submodule preserves the original 64-bit HolyC and assembly source and the native TempleOS build scripts. CI verifies this pin and publishes a source archive with provenance in the build artifact.

**Important build constraint:** upstream documents that TempleOS HolyC is compiled by the TempleOS compiler and cannot be compiled on a normal Linux host. The current GitHub runner therefore verifies and packages the source; it does not pretend to compile HolyC natively on Ubuntu. The in-OS self-hosted build path is documented in [docs/SOURCE_BUILD.md](docs/SOURCE_BUILD.md).

## Feature status

- `sound/` is the repository drop-folder for future `.wav` tracks. The current boot image does not yet include a WAV playback engine, so adding tracks there does not make them play in TempleOS.
- A source-level UHCI USB Mass-Storage driver patch is included for direct full-speed MSC/Bulk-Only devices with 512-byte sectors. It connects USB sectors to the existing RedSea/FAT32 block layer and requests SCSI cache synchronization after writes. It is not active in the downloadable IMG until the self-hosted TempleOS kernel rebuild is completed. See docs/USB_STORAGE.md.
- Mouse movement remains on the stock input path. A smoother cursor requires a kernel-side movement/interpolation change, not just a palette edit.

These limitations are tracked in [the implementation status note](docs/IMPLEMENTATION_STATUS.md).

## QEMU

The CI workflow boots the raw image as a USB device in QEMU and saves a screenshot with the artifact. A local QEMU command is:

```bash
qemu-system-x86_64 -machine pc -m 512M -smp 1 \
  -drive if=none,id=usbdrive,format=raw,file=TempleOS-Dark.img \
  -device piix3-usb-uhci,id=uhci \
  -device usb-storage,drive=usbdrive,bus=uhci.0 \
  -boot order=c
```

## Hardware notes

- TempleOS is a 64-bit operating system; the CPU must support x86-64.
- For QEMU, allocate 2 GB RAM and 4 virtual CPU cores (the upstream TinkerOS QEMU guide uses these settings).
- The USB image uses legacy BIOS/CSM boot, not native UEFI/Secure Boot.
- TempleOS expects compatible VGA and PS/2 keyboard/mouse support. Some newer machines may not provide these through firmware emulation.
- The live USB image boots to a RAM disk. It is intended for trying the system, not silently installing it onto a hard drive.

## Build details

The GitHub Actions workflow downloads the upstream vanilla TempleOS USB image, verifies the embedded original TempleOS ISO, replaces the compressed standard palette source without changing its allocated RedSea file extent, then checks the result and smoke-tests it with QEMU.

The output remains a raw `.img` file with the same byte length as the upstream USB image. The original USB loader and its embedded-image markers are preserved.

## Acknowledgements

- Terry A. Davis for TempleOS.
- The TinkerOS/TempleOS USB image maintainers for the vanilla TempleOS RAM-disk USB loader used as the bootable image base.

This repository is an independent theme customization; it is not an official TempleOS release.
