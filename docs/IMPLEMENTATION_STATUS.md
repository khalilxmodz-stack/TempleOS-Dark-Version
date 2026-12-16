# Implementation status

The current repository is a boot-image customization pipeline, not a complete TempleOS source build. `tools/build_img.py` downloads a prebuilt TempleOS USB image, locates the embedded RedSea image, and patches the standard palette source in-place. The QEMU job validates that image.

## Completed in this revision

- Corrected the dark palette's foreground/background endpoints: index 0 remains charcoal and index 15 is near-white, preserving TempleOS's normal black-background/white-foreground convention.
- Raised the muted-gray color to meet readable contrast on the charcoal background.
- Added automated contrast tests for all 15 foreground/syntax palette entries, requiring at least 4.5:1 against the dark background.
- Documented which parts of the interface are palette-driven and which are not.

## Still requires OS/runtime work

### Persistent USB files — not implemented

The boot image loads TempleOS into a RAM disk. A successful `FileWrite` therefore updates the live RAM-backed filesystem, not the USB stick. The pinned upstream source tree contains ATA/ATAPI block-device drivers and RedSea/FAT32 filesystems, but no USB host-controller or USB Mass-Storage implementation. The USB stick is used by the firmware/boot loader to start the system; that is not runtime USB disk access.

A real persistent USB implementation needs, at minimum:

1. A host-controller driver for the target hardware (for example UHCI/OHCI/EHCI, and preferably xHCI for modern machines).
2. USB device enumeration and Mass Storage Class Bulk-Only Transport.
3. SCSI capacity/read/write commands connected to TempleOS's `CBlkDev` block-device interface.
4. Safe device removal, cache flush/synchronization, and filesystem mount integration.
5. Tests against a writable USB disk in QEMU plus real hardware compatibility checks.

The existing image patcher only replaces a palette source file in a prebuilt image. It does not compile the TempleOS kernel, so inserting uncompiled HolyC driver source into the image would not provide working USB storage. The build must first gain a self-hosted in-TempleOS kernel build stage. Until then, persistent USB saving must be treated as unavailable; do not claim that a live session has been saved.

### Full dark-mode coverage

The 16-color palette now has a readable dark background and foreground and consistent accent colors. This affects palette-indexed graphics, text, and DolDoc/HolyC token colors. It cannot change hard-coded RGB drawing, external bitmaps, or the un-tokenized `EdLite` path. Truly universal dark mode requires auditing those runtime paths and rebuilding the kernel/system from patched HolyC source.

### Smooth mouse movement

Changing mouse sensitivity is not the same as smoothing. True smoothing needs a kernel-side pointer interpolation/filter in the mouse movement path and timing tests; this repository currently patches only the palette in a prebuilt image.

### WAV music playback

The stock sound code provides note/music playback and sound-file generation, but the current runtime does not provide a WAV/PCM file player. Playback needs a PCM output path/audio backend, a WAV parser (including format validation), and a UI/command that enumerates `sound/*.wav`. The new folder is ready to receive source tracks, but is not yet packed into the boot image.

## Validation

CI applies and verifies the USB source patch, runs palette and patcher tests, archives the patched TempleOS source tree, rebuilds the existing raw .img from a prebuilt kernel, and boots that image under QEMU. The QEMU smoke test does not execute the new driver; the workflow therefore validates source integration and the old boot image, not compiled USB storage.
