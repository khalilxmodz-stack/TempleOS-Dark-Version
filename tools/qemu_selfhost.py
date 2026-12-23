#!/usr/bin/env python3
"""Self-host TempleOS kernel in QEMU and prove USB file persistence across reset."""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SECTOR_SIZE = 512
PARTITION_OFFSET = 2048 * SECTOR_SIZE
USB_PAYLOAD = "TempleOS USB storage persistence check 2026.\n"


def run_checked(argv: list[str], *, log: Path | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(
        argv, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        errors="replace",
    )
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as stream:
            stream.write("$ " + " ".join(argv) + "\n")
            stream.write(result.stdout + "\n")
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(argv)}\n"
            f"{result.stdout[-6000:]}"
        )
    return result


def require_tools() -> None:
    missing = [
        name for name in (
            "qemu-system-x86_64", "parted", "mkfs.fat", "mcopy", "mtype"
        ) if shutil.which(name) is None
    ]
    if missing:
        raise RuntimeError("Required host tools are missing: " + ", ".join(missing))


def mtools_spec(image: Path) -> str:
    return f"{image.resolve()}@@{PARTITION_OFFSET}"


def make_fat32_disk(image: Path, size_mib: int, label: str) -> str:
    image.parent.mkdir(parents=True, exist_ok=True)
    with image.open("wb") as stream:
        stream.truncate(size_mib * 1024 * 1024)
    run_checked(["parted", "-s", str(image), "mklabel", "msdos"])
    run_checked([
        "parted", "-s", str(image), "mkpart", "primary", "fat32",
        "1MiB", "100%",
    ])
    run_checked(["parted", "-s", str(image), "set", "1", "lba", "on"])
    run_checked([
        "mkfs.fat", "-F", "32", "-n", label, "--offset",
        str(PARTITION_OFFSET // SECTOR_SIZE), str(image),
    ])
    return mtools_spec(image)


def populate_build_disk(source: Path, disk: Path, build_script: Path) -> str:
    if not source.is_dir():
        raise RuntimeError(f"TempleOS source tree is missing: {source}")
    spec = make_fat32_disk(disk, 4096, "TOSBUILD")
    children = sorted(
        (item for item in source.iterdir() if not item.name.startswith(".")),
        key=lambda item: item.name.casefold(),
    )
    if not children:
        raise RuntimeError("TempleOS source tree is empty")
    run_checked(["mcopy", "-s", "-i", spec, *map(str, children), "::/"])
    run_checked(["mcopy", "-i", spec, str(build_script), "::/BuildKernel.HC"])
    return spec


def make_usb_test_disk(disk: Path, work: Path) -> str:
    spec = make_fat32_disk(disk, 256, "TOSUSBTEST")
    marker = work / "TEMPLEOS.TEST"
    marker.write_text("TEMPLEOS USB persistence test disk\n", encoding="ascii")
    run_checked(["mcopy", "-i", spec, str(marker), "::/TEMPLEOS.TEST"])
    return spec


def monitor_read(sock: socket.socket, timeout: float = 0.25) -> bytes:
    sock.settimeout(timeout)
    chunks: list[bytes] = []
    while True:
        try:
            part = sock.recv(4096)
            if not part:
                break
            chunks.append(part)
        except (TimeoutError, socket.timeout):
            break
    return b"".join(chunks)


def monitor_command(sock: socket.socket, command: str, pause: float = 0.25) -> bytes:
    sock.sendall((command + "\n").encode("ascii"))
    time.sleep(pause)
    return monitor_read(sock)


def connect_monitor(path: Path, process: subprocess.Popen, timeout: int = 30) -> socket.socket:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("QEMU exited before its monitor became ready")
        if path.exists():
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.connect(str(path))
                monitor_read(sock)
                return sock
            except OSError:
                sock.close()
        time.sleep(0.2)
    raise RuntimeError("QEMU monitor socket did not become ready")


def start_qemu(args: list[str], monitor_path: Path, log_path: Path) -> tuple[subprocess.Popen, socket.socket]:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_stream = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=log_stream,
    )
    try:
        monitor = connect_monitor(monitor_path, process)
        return process, monitor
    except Exception:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        log_stream.close()
        raise


def finish_qemu(process: subprocess.Popen, monitor: socket.socket) -> None:
    try:
        monitor_command(monitor, "quit", 0.2)
    except OSError:
        pass
    monitor.close()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def qemu_screenshot(monitor: socket.socket, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    monitor_command(monitor, f"screendump {path.resolve()}", 1.0)


def mtype(spec: str, name: str) -> str | None:
    result = subprocess.run(
        ["mtype", "-i", spec, f"::/{name}"],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        errors="replace",
    )
    return result.stdout if result.returncode == 0 else None


def wait_for_marker(
    spec: str, name: str, expected: str, process: subprocess.Popen,
    timeout: int, stage: str,
) -> str:
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                f"QEMU stopped during {stage}; last marker content: {last!r}"
            )
        value = mtype(spec, name)
        if value is not None:
            last = value.strip()
            if expected in last:
                return value
            if last and any(
                marker in last for marker in (
                    "USB_WRITE_READ_FAIL", "USB_PERSISTENCE_FAIL"
                )
            ):
                raise RuntimeError(f"{stage} reported failure: {last}")
        time.sleep(2)
    raise RuntimeError(
        f"Timed out waiting for {expected!r} during {stage}; "
        f"last marker content was {last!r}"
    )


def qemu_common() -> list[str]:
    return [
        "qemu-system-x86_64", "-machine", "pc",
        "-accel", "tcg,thread=multi", "-m", "2G", "-smp", "4",
        "-device", "piix3-usb-uhci,id=uhci",
        "-display", "vnc=127.0.0.1:19",
        "-no-shutdown", "-d", "guest_errors,cpu_reset",
    ]



def save_build_diagnostics(build_spec: str, work: Path, error: BaseException) -> None:
    markers = ("HOMESTRT.OK", "BLDSTART.OK", "BLDDONE.OK")
    lines = [f"error={type(error).__name__}: {error}"]
    for name in markers:
        value = mtype(build_spec, name)
        lines.append(f"{name}={value.strip() if value is not None else '<missing>'}")
    (work / "selfhost-diagnostics.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def run_selfhost_build(
    bootstrap: Path, build_disk: Path, build_spec: str,
    output_iso: Path, screenshot: Path, log_path: Path,
    work: Path, timeout: int,
) -> None:
    monitor_path = work / "build-monitor.sock"
    qemu_args = qemu_common() + [
        "-drive", f"if=none,id=bootstrap,format=raw,file={bootstrap.resolve()}",
        "-device", "usb-storage,drive=bootstrap,bus=uhci.0,bootindex=1",
        "-drive", f"if=none,id=builddisk,format=raw,file={build_disk.resolve()}",
        "-device", "ide-hd,drive=builddisk,bus=ide.0,bootindex=2",
        "-boot", "menu=off",
        "-monitor", f"unix:{monitor_path},server,nowait",
    ]
    process, monitor = start_qemu(qemu_args, monitor_path, log_path)
    try:
        # The USB RAM-disk loader asks whether to install to a drive. Decline.
        monitor_command(monitor, "sendkey n", 0.4)
        time.sleep(1)
        monitor_command(monitor, "sendkey ret", 0.4)
        wait_for_marker(
            build_spec, "HOMESTRT.OK", "HOME_START_OK",
            process, min(timeout, 180), "StartOS hook and IDE mount",
        )
        print("TEMPLEOS_STARTOS_HOOK_OK")
        wait_for_marker(
            build_spec, "BLDSTART.OK", "BUILD_STARTED",
            process, min(timeout, 180), "BuildKernel.HC launch",
        )
        print("TEMPLEOS_BUILD_SCRIPT_STARTED")
        wait_for_marker(
            build_spec, "BLDDONE.OK", "SELFHOST_BUILD_OK",
            process, timeout, "in-guest HolyC Compiler/Kernel build",
        )
        qemu_screenshot(monitor, screenshot)
        print("TEMPLEOS_SELFHOST_BUILD_OK")
    except Exception as exc:
        save_build_diagnostics(build_spec, work, exc)
        try:
            qemu_screenshot(monitor, screenshot)
        except Exception:
            pass
        raise
    finally:
        finish_qemu(process, monitor)

    output_iso.parent.mkdir(parents=True, exist_ok=True)
    run_checked([
        "mcopy", "-i", build_spec, "::/Tmp/MyDistro.ISO.C", str(output_iso),
    ], log=log_path)
    if not output_iso.is_file() or output_iso.stat().st_size < 1024 * 1024:
        raise RuntimeError("TempleOS did not produce a valid-sized distro ISO")
    with output_iso.open("rb") as stream:
        stream.seek(16 * 2048 + 1)
        descriptor = stream.read(5)
    if descriptor != b"CD001":
        raise RuntimeError("The rebuilt image has no ISO-9660 primary volume descriptor")
    if output_iso.stat().st_size % 2048:
        raise RuntimeError("The rebuilt ISO size is not a multiple of 2048 bytes")
    print(f"TEMPLEOS_REBUILT_ISO_OK: {output_iso} ({output_iso.stat().st_size} bytes)")


def run_usb_persistence_test(
    iso: Path, usb_disk: Path, usb_spec: str, screenshot: Path,
    log_path: Path, work: Path, timeout: int,
) -> tuple[str, str]:
    monitor_path = work / "test-monitor.sock"
    qemu_args = qemu_common() + [
        "-cdrom", str(iso.resolve()), "-boot", "order=d,menu=off",
        "-drive", f"if=none,id=usbtest,format=raw,file={usb_disk.resolve()}",
        "-device", "usb-storage,drive=usbtest,bus=uhci.0",
        "-monitor", f"unix:{monitor_path},server,nowait",
    ]
    process, monitor = start_qemu(qemu_args, monitor_path, log_path)
    try:
        # First boot must create and read back the test file on the USB device.
        first = wait_for_marker(
            usb_spec, "USBTEST.RES", "USB_WRITE_READ_OK",
            process, timeout, "first USB write/read boot",
        )
        print("USB_FIRST_BOOT_WRITE_READ_OK")
        # Reset the VM while leaving the same USB disk attached.
        monitor_command(monitor, "system_reset", 1.0)
        second = wait_for_marker(
            usb_spec, "USBTEST.RES", "USB_PERSISTENCE_OK",
            process, timeout, "USB persistence after QEMU reboot",
        )
        qemu_screenshot(monitor, screenshot)
        print("USB_PERSISTENCE_OK")
    except Exception:
        try:
            qemu_screenshot(monitor, screenshot)
        except Exception:
            pass
        raise
    finally:
        finish_qemu(process, monitor)

    final_result = mtype(usb_spec, "USBTEST.RES")
    final_payload = mtype(usb_spec, "USBTEST.TXT")
    if not final_result or "USB_PERSISTENCE_OK" not in final_result:
        raise RuntimeError(f"Final USB result file is not persistent: {final_result!r}")
    if final_payload != USB_PAYLOAD:
        raise RuntimeError(f"USB payload did not survive reboot: {final_payload!r}")
    return final_result, final_payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the TempleOS kernel in-guest, then test USB persistence."
    )
    parser.add_argument("--bootstrap-image", type=Path, required=True)
    parser.add_argument("--source-tree", type=Path, required=True)
    parser.add_argument("--output-iso", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("dist/selfhost"))
    parser.add_argument("--build-timeout", type=int, default=1500)
    parser.add_argument("--usb-timeout", type=int, default=240)
    args = parser.parse_args()

    require_tools()
    bootstrap = args.bootstrap_image.resolve()
    source = args.source_tree.resolve()
    work = args.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if not bootstrap.is_file():
        raise RuntimeError(f"Bootstrap image is missing: {bootstrap}")

    build_script = work / "BuildKernel.HC"
    build_script.write_text(
        """Drv('C');
Cd("/");
U8 started[]="BUILD_STARTED";
if (!FileWrite("C:/BLDSTART.OK",started,sizeof(started)-1)) throw('BuildStart');
if (!IsDir("/Tmp")) DirMk("/Tmp");
#include "C:/Misc/DoDistro.HC";
CDirEntry de;
U8 status[]="SELFHOST_BUILD_OK";
if (!FileFind("C:/Tmp/MyDistro.ISO.C",&de,FUF_JUST_FILES)) throw('Build');
if (de.size<0x100000) throw('Build');
Free(de.full_name);
if (!FileWrite("C:/BLDDONE.OK",status,sizeof(status)-1)) throw('File');
""",
        encoding="ascii",
    )

    build_disk = work / "templeos-build-disk.img"
    build_spec = populate_build_disk(source, build_disk, build_script)
    build_screen = work / "selfhost-build.ppm"
    build_log = work / "selfhost-build.log"
    run_selfhost_build(
        bootstrap, build_disk, build_spec, args.output_iso.resolve(),
        build_screen, build_log, work, args.build_timeout,
    )

    usb_disk = work / "usb-persistence-test.img"
    usb_spec = make_usb_test_disk(usb_disk, work)
    test_screen = work / "usb-persistence.ppm"
    test_log = work / "usb-persistence.log"
    final_result, final_payload = run_usb_persistence_test(
        args.output_iso.resolve(), usb_disk, usb_spec, test_screen,
        test_log, work, args.usb_timeout,
    )
    (work / "USBTEST.RES").write_text(final_result, encoding="ascii")
    (work / "USBTEST.TXT").write_text(final_payload, encoding="ascii")
    report = (
        "TEMPLEOS_SELFHOST_BUILD_OK\n"
        "TEMPLEOS_REBUILT_ISO_OK\n"
        "USB_FIRST_BOOT_WRITE_READ_OK\n"
        "USB_PERSISTENCE_OK\n"
        f"iso_bytes={args.output_iso.stat().st_size}\\n"
        f"iso_sha256={__import__('hashlib').sha256(args.output_iso.read_bytes()).hexdigest()}\\n"
    )
    (work / "SelfHost-USB-Persistence-Report.txt").write_text(report, encoding="ascii")
    print("QEMU_SELFHOST_AND_USB_PERSISTENCE_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"QEMU_SELFHOST_FAILED: {exc}", file=sys.stderr)
        raise
