# Building from the TempleOS source

## Pinned source

This repository tracks the upstream source as a Git submodule:

- Repository: https://github.com/cia-foundation/TempleOS
- Branch snapshot: `archive`
- Pinned commit: `c26482bb6ad3f80106d28504ec5db3c6a360732c`
- Local path: `upstream/TempleOS/`

The pin includes the HolyC compiler sources, kernel sources, device/file-system code, editor, sound subsystem, mouse implementation, graphics palette, and the upstream distribution scripts.

## Why the build is self-hosted

The upstream `ReadMe.TXT` explicitly states that TempleOS source uses HolyC and assembly, is compiled by the TempleOS compiler, and cannot be compiled outside TempleOS. A normal Ubuntu/GitHub Actions runner cannot honestly claim to compile the HolyC kernel with GCC or Clang.

The native build definitions are:

- `upstream/TempleOS/Compiler/Compiler.PRJ`
- `upstream/TempleOS/Kernel/Kernel.PRJ`

The upstream installer `Adam/Opt/Boot/BootDVDIns.HC` calls TempleOS `Cmp()` on both `/Compiler/Compiler` and `/Kernel/Kernel`. The upstream distribution recipe is `Misc/DoDistro.HC`; it rebuilds the DVD boot kernel, copies the system source/runtime tree and produces a RedSea ISO via `RedSeaISO()`.

## Self-host build path

1. Boot the TempleOS bootstrap image in a 64-bit QEMU machine with at least 512 MiB RAM. The current smoke test uses 2 GiB and 4 vCPUs.
2. Ensure TempleOS has a writable destination drive mounted and selected. The upstream `MakeMyISO()` routine refuses to proceed when `DrvIsWritable` is false.
3. Apply the project's HolyC patches to the mounted TempleOS source tree. CI uses tools/apply_source_patches.py --source upstream/TempleOS to apply Dracula defaults, the UHCI USB MSC/Bulk-Only/SCSI driver, the EdLite HolyC lexer/color renderer, and the kernel mouse filter to the pinned source snapshot; apply the same patches to the writable in-guest source tree before compiling.
4. Run the upstream distribution recipe from within TempleOS:

   ```holyc
   #include "::/Misc/DoDistro.HC";
   ```

   The upstream script invokes `BootDVDIns`, which compiles the compiler and kernel with TempleOS `Cmp()`, stages the boot kernel and creates `/Tmp/MyDistro.ISO.C` with `RedSeaISO()`.

5. Validate the resulting ISO in QEMU before converting/repackaging it as a raw USB `.img`.

Do not run the installer against a drive containing data you need: the boot/install utilities can write boot sectors and filesystems. The repository's current CI does not yet automate this interactive in-guest stage.

## What CI does now

GitHub Actions checks out the exact submodule commit, verifies the upstream build recipe and required source files, archives the source tree with a SHA-256 checksum, runs the dark-palette unit tests, and then retains the existing boot-image smoke test. The current .img is still generated from the upstream USB bootstrap image; it is **not yet** the output of an automated self-hosted HolyC rebuild. CI applies and archives the Dracula, USB, EdLite syntax-color, and kernel mouse-filter source changes. The Dracula palette, DolDoc defaults, HomeSys startup, menu and wallpaper are patched into the current image; the USB driver, EdLite renderer/lexer, and mouse filter remain source-only until TempleOS compiles a new kernel. CI does not compile that kernel or exercise USB read/write operations. The QEMU smoke-test process is bounded by a 180-second CI timeout so a stalled emulator reports a failure instead of hanging indefinitely.

## Next integration milestones

- Add a self-hosted QEMU stage that compiles the patched kernel inside TempleOS and packages a new boot image.
- Attach a second writable USB disk to QEMU, run USBStorageWriteTest, reboot the guest, and require USBStorageVerifyTest to pass before publishing the rebuilt image.
- Add a deterministic writable QEMU build disk and non-interactive in-guest build/transfer mechanism.
- Build and smoke-test a fresh ISO/IMG from the patched source tree.
- Only after the self-host build is stable, add the editor lexer/colorizer, mouse filtering, persistent USB storage path, and WAV/PCM playback to the actual source build.
