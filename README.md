# TempleOS Dracula Edition

A Dracula-themed TempleOS edition with source-level kernel changes for UHCI USB mass storage, HolyC syntax coloring in EdLite, and kernel-side mouse smoothing.

## Dracula theme

The 16-color palette uses Dracula-inspired colors: charcoal background (#282A36), near-white foreground (#F8F8F2), purple (#BD93F9), pink (#FF79C6), cyan (#8BE9FD), green (#50FA7B), orange (#FFB86C), yellow (#FFFFA5) and red (#FF5555). Automated tests require at least 4.5:1 contrast for every palette color against the background.

The build also patches the independent TempleOS defaults for terminals, DolDoc windows, menus and desktop status text so the theme is not limited to the VGA palette.

## Download the rebuilt ISO

The GitHub Actions workflow now performs a native self-hosted build:

1. It prepares the patched upstream TempleOS source tree.
2. It boots the bootstrap image in QEMU and compiles the Compiler and Kernel using TempleOS Cmp() from inside the guest.
3. It creates a new RedSea ISO with the upstream DoDistro.HC recipe.
4. It boots that ISO again with a separate USB test disk, writes and reads a file, resets the VM, and verifies the file after reboot.
5. It publishes the ISO only if both the in-guest build and the two-boot USB persistence test pass.

Open the repository's Actions tab and download the TempleOS-Dark-SelfHosted-ISO artifact from the latest successful run. The main output is TempleOS-Dark-Rebuilt.iso. The artifact also includes QEMU screenshots, logs, source provenance, and the persistence report.

## Kernel features

- **USB storage:** UHCI 1.1 + USB MSC Bulk-Only Transport with SCSI transparent commands; MBR and 512-byte sectors; FAT32/RedSea file-system integration. The CI artifact is gated by a second-boot USB persistence check.
- **EdLite syntax coloring:** HolyC lexer categories for keywords, scalar types, strings, characters, numbers, comments, directives and operators; actual raw character color output in text/VGA paths.
- **Mouse smoothing:** time-based pointer filtering in the kernel/window-manager update path with immediate button transitions.
- **Audio:** no WAV/PCM file playback engine is included yet.

Read docs/SOURCE_BUILD.md, docs/USB_STORAGE.md, and docs/IMPLEMENTATION_STATUS.md for implementation details and support limits.

## Hardware and emulator notes

- TempleOS is x86-64 only.
- QEMU is configured with 2 GiB RAM and a PIIX3 UHCI USB controller for the persistence test.
- The USB MSC driver is an initial UHCI/full-speed implementation; xHCI-only controllers, USB hubs, UAS, and GPT are not currently supported.

## Acknowledgements

- Terry A. Davis for TempleOS.
- The TinkerOS/TempleOS USB image maintainers for the vanilla TempleOS USB RAM-disk bootstrap image.

This is an independent customization, not an official TempleOS release.
