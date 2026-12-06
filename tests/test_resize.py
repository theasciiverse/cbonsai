#!/usr/bin/env python3
"""Verify resize redraws preserve geometry in static and live modes."""

import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time


def set_size(fd, rows, columns):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))


def read_until(fd, expected, timeout):
    output = bytearray()
    deadline = time.monotonic() + timeout
    while expected not in output and time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], deadline - time.monotonic())
        if ready:
            try:
                output.extend(os.read(fd, 65536))
            except OSError:
                break
    return expected in output


def run_resize_case(binary, options, sizes):
    child, terminal = pty.fork()
    if child == 0:
        os.environ["TERM"] = "xterm-256color"
        os.execv(binary, [binary, *options, "--seed", "1"])

    try:
        set_size(terminal, 24, 80)
        time.sleep(0.3)
        for rows, columns, base_visible in sizes:
            set_size(terminal, rows, columns)
            if base_visible:
                base_row = rows - 3
                base_column = columns // 2 - 15 + 1
                position = bytes([27]) + f"[{base_row};{base_column}H".encode()
                if not read_until(terminal, position, 3):
                    raise AssertionError(
                        f"redraw did not reposition the base at {rows}x{columns}"
                    )
            else:
                time.sleep(0.1)
                if os.waitpid(child, os.WNOHANG)[0]:
                    raise AssertionError(f"program exited at narrow size {rows}x{columns}")
        os.write(terminal, b"q")
        os.waitpid(child, 0)
    finally:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
        os.close(terminal)


def main():
    binary = os.path.abspath(sys.argv[1])
    sizes = ((40, 100, True), (24, 10, False), (32, 70, True),
             (45, 120, True), (24, 80, True))
    run_resize_case(binary, [], sizes)
    run_resize_case(binary, ["--live", "--time", "0.01"], sizes)
    print("ok: static and live redraws use resized terminal dimensions")


if __name__ == "__main__":
    main()
