# TempleOS Dracula Edition

A Dracula-themed TempleOS edition. It keeps the original TempleOS behavior while changing the standard VGA palette and default terminal, DolDoc, menu and desktop status colors.

## Dracula theme

The 16-color palette uses Dracula-inspired colors: charcoal background (#282A36), near-white foreground (#F8F8F2), purple (#BD93F9), pink (#FF79C6), cyan (#8BE9FD), green (#50FA7B), orange (#FFB86C), yellow (#FFFFA5) and red (#FF5555). Automated tests require at least 4.5:1 contrast for every palette color against the background.

The earlier light-window issue happened because TempleOS has text/window defaults independent of the VGA palette. The image build now patches these runtime HolyC sources inside the embedded ISO:
- HomeSys.HC: both user and server terminals start with light text on a dark background.
- Adam/DolDoc/DocNew.HC: new DolDoc windows and popups use dark defaults.
- Adam/Menu.HC: pull-down menus use a dark surface with a Dracula-purple accent.
- Adam/WallPaper.HC: desktop status text uses a dark surface with cyan, yellow, orange and red accents.
- Kernel/KTask.HC: the default task attribute is changed in the source archive for the next self-hosted kernel rebuild.

The first four Dracula changes are patched into the current boot image. The new EdLite HolyC lexer/color renderer and kernel mouse filter are patched into the source archive and become active only after TempleOS compiles and boots the patched kernel. Applications that deliberately override their own colors or draw hard-coded RGB graphics can still look different.

## Download the bootable USB image

The build produces TempleOS-Dark.img, a raw USB disk image. It does not produce an ISO.

1. Open the repository's Actions tab.
2. Open the latest successful Build TempleOS Dark USB image run.
3. Download the TempleOS-Dark-Edition-IMG artifact and extract TempleOS-Dark.img.
4. Write the .img to a USB drive with balenaEtcher, Raspberry Pi Imager, or Rufus in DD mode. Writing the image erases the selected USB drive.

The image is based on the vanilla TempleOS USB RAM-disk loader. The operating system runs from RAM; changes made during a live session are not automatically saved to the USB drive. Persistent USB saving is not implemented in the downloadable image yet.

## Upstream TempleOS source

The exact upstream source snapshot is pinned as a Git submodule at upstream/TempleOS:
cia-foundation/TempleOS@c26482bb6ad3f80106d28504ec5db3c6a360732c. CI verifies and packages the patched source tree with provenance.

Important build constraint: TempleOS HolyC is compiled by the TempleOS compiler and cannot be compiled on a normal Linux host. The current GitHub runner verifies and packages source; it does not compile HolyC natively on Ubuntu. The in-OS self-hosted build path is documented in docs/SOURCE_BUILD.md.

## Feature status

- The sound folder is a drop-folder for future .wav tracks. The current boot image does not include a WAV playback engine.
- A source-level UHCI USB Mass-Storage driver is included for supported direct-attached full-speed MSC/Bulk-Only devices. It is not active in the downloadable IMG until the self-hosted TempleOS kernel rebuild is completed. See docs/USB_STORAGE.md.
- The source patch adds a kernel-side time-based low-pass mouse-position filter; it is not active in the prebuilt download until a patched kernel is rebuilt and booted.
- EdLite source now includes HolyC token coloring for keywords, types, strings, characters, numbers, comments, preprocessor directives and operators.

These limitations are tracked in docs/IMPLEMENTATION_STATUS.md.

## QEMU

The CI workflow boots the raw image as a USB device in QEMU and saves a screenshot with the artifact.

## Hardware notes

- TempleOS is a 64-bit operating system; the CPU must support x86-64.
- For QEMU, allocate 2 GB RAM and 4 virtual CPU cores.
- The USB image uses legacy BIOS/CSM boot, not native UEFI/Secure Boot.
- TempleOS expects compatible VGA and PS/2 keyboard/mouse support.

## Build details

The GitHub Actions workflow starts from the upstream raw USB image, patches the embedded palette and Dracula runtime/source files without changing the ISO or USB image size, then smoke-tests the result under QEMU. It also archives the patched source tree and records the upstream source pin.

## Acknowledgements

- Terry A. Davis for TempleOS.
- The TinkerOS/TempleOS USB image maintainers for the vanilla TempleOS USB RAM-disk loader.

This repository is an independent theme customization; it is not an official TempleOS release.
