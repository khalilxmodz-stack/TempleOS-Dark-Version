# Implementation status

The repository builds a customized TempleOS USB boot image from the upstream prebuilt RAM-disk image. The current pipeline patches the embedded palette and selected runtime HolyC source files, verifies the edits, and smoke-tests the resulting image in QEMU.

## Completed in this revision

- Replaced the previous Visual Studio-inspired palette with a Dracula palette: charcoal background and readable purple, pink, cyan, green, orange, yellow and red accents.
- Fixed the common light-window defaults that a palette-only edit cannot change:
  - HomeSys.HC sets user and server terminal task text to light-on-dark.
  - Adam/DolDoc/DocNew.HC makes new DolDoc windows and popups use dark text defaults.
  - Adam/Menu.HC gives pull-down menus a dark surface and Dracula-purple accent.
  - Adam/WallPaper.HC gives the desktop status overlay a dark surface with colored accents.
- Updated the Kernel/KTask.HC source default for the next self-hosted TempleOS kernel rebuild.
- Added automated palette-contrast and runtime-source patch tests.

The first four source changes are patched into the current embedded ISO. The Kernel/KTask.HC default is only changed in source; it is not active in the prebuilt kernel in the downloadable image.

## Remaining kernel/runtime work

### Persistent USB files — not active in the downloadable image

A source-level UHCI USB Mass Storage implementation is included, but the current image pipeline does not compile HolyC. It therefore does not activate the driver in the prebuilt kernel. The live session still runs from a RAM disk, and files written during a session are not guaranteed to survive reboot.

### EdLite HolyC syntax highlighting — source patch added

EdLite now has a lightweight HolyC lexer for keywords, built-in scalar types, string and character literals, numbers, line/block comments, preprocessor directives and operators. The editor opts into colored raw output only while it is open and restores the previous text attribute and raw flags on exit. RawPutChar uses the task text attribute in text mode and writes foreground bits through the VGA color planes in graphics mode.

### Kernel mouse smoothing — source patch added

The kernel mouse state keeps the raw target position separate from the filtered cursor position. A time-based low-pass filter advances the visible pointer each window-manager frame. Button transitions remain immediate, and pointer position snaps to the target when a button is pressed so clicks do not land at a lagging cursor location.

### Runtime activation status

The EdLite, RawPutChar and mouse changes are patched into the archived source tree. The current CI still packages the upstream prebuilt kernel, so these changes are not active in TempleOS-Dark.img until an in-guest self-hosted kernel rebuild is completed and booted.

### WAV music playback

The stock sound code provides note/music playback and sound-file generation, but the current runtime does not include a WAV/PCM file player.

## Validation

CI patches the embedded ISO source files, verifies that the patched files can be found and decoded after writing, checks Dracula palette contrast, applies and verifies the USB source patch, runs unit tests, rebuilds the raw .img from the upstream prebuilt kernel, and boots the result under QEMU. The QEMU smoke test confirms bootability; it does not compile or execute the new USB driver.
