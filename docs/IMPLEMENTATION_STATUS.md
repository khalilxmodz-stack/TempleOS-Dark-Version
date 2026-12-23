# Implementation status

## Kernel build pipeline

The CI workflow now has a self-hosted TempleOS build path. GitHub Actions creates a temporary IDE/FAT32 source disk, boots the bootstrap image in QEMU, and runs the upstream Misc/DoDistro.HC recipe inside TempleOS. That recipe calls the native Cmp() compiler for the Compiler and Kernel projects, then packages a new RedSea ISO. The output artifact is the ISO extracted from that in-guest build, not the old palette-only bootstrap image.

The workflow is configured to fail unless the new ISO has a valid ISO-9660 volume descriptor and QEMU can boot it.

## USB storage

The UHCI + MSC/Bulk-Only/SCSI driver is integrated into the kernel sources. The workflow attaches a separate MBR/FAT32 USB disk to the rebuilt ISO, performs a file write/read on first boot, resets the VM with the same disk attached, and verifies the same file after the second boot. The host independently checks the result file and payload after QEMU exits.

Runtime activation is considered proven only when the GitHub Actions run records USB_PERSISTENCE_OK and completes successfully. Static tests alone do not count as USB validation.

## EdLite syntax coloring

EdLite has a HolyC lexer for keywords, built-in types, strings, character literals, numbers, comments, preprocessor directives, and operators. The editor enables RWF_COLOR only while active and restores the prior text attributes and raw flags on exit. RawPutChar uses the task text attribute in text mode and writes the foreground color through the VGA planes in graphics mode.

The self-hosted build compiles these changes into the rebuilt kernel. A separate pixel-level/editor-interaction test is still outstanding.

## Kernel mouse smoothing

The kernel mouse state keeps a target position separately from the filtered cursor position. A time-based low-pass filter advances the visible pointer each window-manager frame. Button transitions remain immediate, and the pointer snaps to the target on a button press. The changes are compiled into the same self-hosted kernel; smoothness still needs interactive mouse-motion testing beyond boot smoke.

## WAV/PCM playback

The current runtime does not include a WAV/PCM file player. This remains separate work.

## Honest validation rule

Do not mark the new kernel or USB persistence as runtime-verified unless the latest self-hosted QEMU workflow passes and its artifacts include the rebuilt ISO, both QEMU screenshots/logs, and the post-reboot USB result.
