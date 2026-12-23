# Building the patched TempleOS kernel inside TempleOS

## Pinned source and compiler

The project pins the upstream TempleOS source at:

- Repository: https://github.com/cia-foundation/TempleOS
- Commit: c26482bb6ad3f80106d28504ec5db3c6a360732c
- Project patching: tools/apply_source_patches.py

TempleOS HolyC is compiled by the TempleOS compiler. GitHub Actions therefore does not pretend to compile the kernel with GCC or Clang. It boots an unmodified TempleOS bootstrap image in QEMU and runs the native build recipe inside the guest.

## Automated self-hosted build

The workflow performs these steps:

1. Check out the pinned source and apply the Dracula, UHCI USB MSC, EdLite lexer/color, and mouse-filter patches.
2. Create a temporary MBR/FAT32 IDE disk. The patched source tree and BuildKernel.HC are copied into its root.
3. Patch only the temporary bootstrap image's HomeSys.HC startup. It calls MountIDEAuto and runs C:/BuildKernel.HC only when that file exists on the build disk. The ordinary rebuilt ISO does not contain this bootstrap hook.
4. Boot the USB RAM-disk bootstrap image in QEMU, with the FAT32 source disk attached as an IDE hard drive. BuildKernel.HC selects C:, creates C:/Tmp, and includes the upstream C:/Misc/DoDistro.HC.
5. DoDistro.HC calls BootDVDIns, which invokes the in-guest TempleOS Cmp() compiler on /Compiler/Compiler and /Kernel/Kernel. It stages the newly compiled Kernel.BIN.Z into the distro boot directory and creates C:/Tmp/MyDistro.ISO.C through RedSeaISO().
6. After QEMU exits, the host extracts that ISO from the FAT32 build disk and checks its ISO-9660 primary volume descriptor and size.

The bootstrap image is an execution harness only. The published TempleOS-Dark-Rebuilt.iso is extracted from the image built by the in-guest TempleOS compiler/distribution recipe.

## Separate USB persistence test

The workflow creates a second, freshly formatted MBR/FAT32 disk and attaches it to the rebuilt ISO under a PIIX3 UHCI controller. It places a unique TEMPLEOS.TEST marker on this disk. The rebuilt kernel must enumerate the USB mass-storage device and mount its FAT32 partition.

HomeSys.HC includes USBStorageTest.HC. On startup, USBStorageAutoBootTest() searches only mounted USB MSC drives for the marker. It then:

- On the first boot, writes USBTEST.TXT, reads it back byte-for-byte, and writes USB_WRITE_READ_OK to USBTEST.RES.
- The QEMU harness resets the same VM while keeping the same USB disk attached.
- On the next boot, the startup test reads the original USBTEST.TXT again and changes USBTEST.RES to USB_PERSISTENCE_OK only if the exact payload survived.

The host then closes QEMU and independently reads both files from the USB disk with mtype. The workflow fails if the first write/read marker, the second-boot persistence marker, or the exact payload is missing. A QEMU screenshot and logs for both phases are retained as artifacts.

## Pass criteria and limits

A successful workflow run must show all of the following:

- TEMPLEOS_SELFHOST_BUILD_OK
- TEMPLEOS_REBUILT_ISO_OK
- USB_FIRST_BOOT_WRITE_READ_OK
- USB_PERSISTENCE_OK
- QEMU_SELFHOST_AND_USB_PERSISTENCE_OK

The QEMU storage test exercises the project's initial support boundary: a directly attached full-speed UHCI USB Mass Storage Class device using Bulk-Only Transport, SCSI transparent commands, 512-byte sectors, and an MBR partition table. It does not establish support for xHCI-only controllers, USB hubs, UAS, GPT, or every physical flash drive.

EdLite syntax coloring and mouse smoothing are compiled into the same rebuilt kernel. The workflow verifies their source integration and that the kernel builds/boots; it does not yet provide automated pixel-level editor-color or mouse-motion assertions. Those still require interactive testing in the rebuilt guest.
