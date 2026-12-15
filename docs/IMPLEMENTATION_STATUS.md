# Implementation status

The current repository is a boot-image customization pipeline, not a complete TempleOS source tree. `tools/build_img.py` downloads a prebuilt TempleOS USB image, locates the embedded RedSea image, and patches the existing standard palette source in-place. The QEMU job validates that image.

## Completed in this revision

- Replaced the five-color gray/blue override with a complete 16-entry Visual Studio Dark-inspired palette.
- Added unit tests for all 16 palette entries and for preserving the existing source layout.
- Added `sound/` as the intended repository location for future WAV assets.

## Still requires OS/runtime work

### HolyC syntax coloring

A palette can recolor existing palette-based text and explicit DolDoc highlight regions, but it does not tokenize HolyC source. The current image pipeline does not rebuild or replace the editor/lexer. True Visual Studio-like syntax coloring needs a HolyC lexer/colorizer integrated with the document editor and included in the boot image.

### Persistent USB files

The USB image's boot path loads TempleOS as a RAM disk. `FileWrite` therefore writes into the live RAM-backed filesystem during that session. Keeping changes after reboot requires a writable storage device exposed to TempleOS at runtime, a USB mass-storage/block-device driver, filesystem mounting, and explicit save/copy behavior. The bootable image alone is not a persistent file store.

### Smooth mouse movement

Changing mouse sensitivity is not the same as smoothing. True smoothing needs a kernel-side pointer interpolation/filter in the mouse movement path and timing tests; this repository currently patches only the palette in a prebuilt image.

### WAV music playback

The stock sound code provides note/music playback and sound-file generation, but the current runtime does not provide a WAV/PCM file player. Playback needs a PCM output path/audio backend, a WAV parser (including format validation), and a UI/command that enumerates `sound/*.wav`. The new folder is ready to receive source tracks, but is not yet packed into the boot image.

## Validation

CI runs the palette unit tests, rebuilds the raw `.img`, and boots it under QEMU for the existing smoke test. A successful image build validates the theme patch and boot path only; it does not imply that the runtime features above are implemented.