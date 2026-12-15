#!/usr/bin/env python3
"""Headless QEMU smoke test for the produced TempleOS USB .img."""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def read_monitor(sock: socket.socket) -> bytes:
    sock.settimeout(0.25)
    chunks = []
    try:
        while True:
            part = sock.recv(4096)
            if not part:
                break
            chunks.append(part)
    except (TimeoutError, socket.timeout):
        pass
    return b"".join(chunks)


def command(sock: socket.socket, text: str) -> bytes:
    sock.sendall((text + "\n").encode("ascii"))
    time.sleep(0.2)
    return read_monitor(sock)


def ppm_has_visible_content(path: Path) -> bool:
    data = path.read_bytes()
    if not data.startswith(b"P6"):
        raise RuntimeError("QEMU screendump is not a binary PPM image")
    # QEMU emits: P6 <width> <height> 255 <pixel bytes>.
    parts = data.split(b"\n", 3)
    if len(parts) < 4:
        raise RuntimeError("QEMU screendump header is incomplete")
    dimensions = parts[1].split()
    if len(dimensions) != 2:
        raise RuntimeError("Unexpected QEMU PPM dimensions")
    width, height = map(int, dimensions)
    maxval = parts[2].strip()
    if maxval != b"255":
        raise RuntimeError(f"Unexpected QEMU PPM max value: {maxval!r}")
    pixels = parts[3]
    expected = width * height * 3
    if len(pixels) < expected:
        raise RuntimeError(f"QEMU screenshot is truncated: {len(pixels)} < {expected}")
    sample = pixels[:expected:9]
    visible = sum(1 for value in sample if value > 32)
    if visible < 100:
        raise RuntimeError("QEMU screenshot is almost entirely black")

    # The TinkerOS exception/debugger screen is monochrome. A successfully
    # initialized TempleOS/TinkerOS desktop uses several palette colors.
    colors = {
        tuple(pixels[index:index + 3])
        for index in range(0, expected, 3)
    }
    if len(colors) < 6:
        raise RuntimeError(
            "QEMU reached a monochrome screen (likely debugger/exception), "
            f"only {len(colors)} distinct colors were rendered"
        )
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=45)
    parser.add_argument("--screenshot", type=Path, default=Path("TempleOS-Dark-QEMU.ppm"))
    args = parser.parse_args()

    image = args.image.resolve()
    if not image.is_file() or image.stat().st_size < 32 * 1024 * 1024:
        raise RuntimeError("Output .img is missing or unexpectedly small")

    qemu = "qemu-system-x86_64"
    with tempfile.TemporaryDirectory(prefix="templeos-dark-qemu-") as tmp:
        monitor_path = os.path.join(tmp, "monitor.sock")
        log_path = os.path.join(tmp, "qemu.log")
        command_line = [
            qemu, "-machine", "pc", "-accel", "tcg,thread=multi",
            "-m", "2G", "-smp", "4",
            "-drive", f"if=none,id=usbdrive,format=raw,file={image}",
            "-device", "piix3-usb-uhci,id=uhci",
            "-device", "usb-storage,drive=usbdrive,bus=uhci.0",
            "-boot", "order=c,menu=off",
            "-display", "vnc=127.0.0.1:19",
            "-monitor", f"unix:{monitor_path},server,nowait",
            "-no-reboot", "-no-shutdown",
            "-d", "guest_errors,cpu_reset", "-D", log_path,
        ]
        process = subprocess.Popen(
            command_line, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )
        monitor = None
        try:
            deadline = time.time() + 20
            while time.time() < deadline:
                if process.poll() is not None:
                    error = process.stderr.read().decode("utf-8", "replace")
                    raise RuntimeError(f"QEMU exited during startup: {error[-4000:]}")
                if os.path.exists(monitor_path):
                    try:
                        monitor = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                        monitor.connect(monitor_path)
                        break
                    except OSError:
                        if monitor is not None:
                            monitor.close()
                        monitor = None
                time.sleep(0.25)
            if monitor is None:
                raise RuntimeError("QEMU monitor did not become available")

            read_monitor(monitor)
            # The USB RAM-disk loader's prompt recommends not installing to disk.
            command(monitor, "sendkey n")
            time.sleep(1)
            command(monitor, "sendkey ret")
            time.sleep(args.seconds)
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            result = command(monitor, f"screendump {args.screenshot.resolve()}")
            time.sleep(1)
            if process.poll() is not None:
                error = process.stderr.read().decode("utf-8", "replace")
                raise RuntimeError(f"QEMU exited before screenshot: {error[-4000:]}")
            if not args.screenshot.is_file():
                raise RuntimeError(f"QEMU screendump failed: {result.decode('utf-8', 'replace')}")
            ppm_has_visible_content(args.screenshot)
            if Path(log_path).exists():
                log = Path(log_path).read_text(errors="replace")
                if "Triple fault" in log:
                    raise RuntimeError("QEMU reported a guest triple fault")
            print(f"QEMU_BOOT_SMOKE_OK: screenshot={args.screenshot}")
            return 0
        finally:
            if monitor is not None:
                monitor.close()
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"QEMU_SMOKE_FAILED: {exc}", file=sys.stderr)
        raise
