#!/usr/bin/env python3
"""Read and change the boot loader's settings (its "environment").

The pad keeps two copies of 128 KB. Each starts with a checksum and a counter;
the copy with the highest counter wins.

  bootenv.py FILE                     show the settings
  bootenv.py FILE NAME=VALUE ...      change settings and write the file back
"""
import pathlib
import sys
import zlib

SIZE = 0x20000


def unpack(data):
    """Return (counter, settings), or None if the copy is damaged."""
    data = data[:SIZE]
    if len(data) < SIZE or zlib.crc32(data[5:]) != int.from_bytes(data[:4], "little"):
        return None
    settings = {}
    for item in data[5:].split(b"\0"):
        if not item:
            break
        name, _, value = item.decode().partition("=")
        settings[name] = value
    return data[4], settings


def pack(settings, counter=1):
    body = b"".join(f"{k}={v}".encode() + b"\0" for k, v in settings.items()) + b"\0"
    if len(body) > SIZE - 5:
        raise ValueError("too many settings")
    body = body.ljust(SIZE - 5, b"\0")
    return zlib.crc32(body).to_bytes(4, "little") + bytes([counter]) + body


def newest(first, second):
    """Pick the copy the boot loader would use."""
    a, b = unpack(first), unpack(second)
    if a is None or b is None:
        return (a or b or (0, None))[1]
    # The counter runs from 0 to 255 and starts over.
    newer_b = (b[0] - a[0]) % 256 in range(1, 128)
    return (b if newer_b else a)[1]


if __name__ == "__main__":
    file = pathlib.Path(sys.argv[1])
    found = unpack(file.read_bytes())
    if found is None:
        sys.exit("The checksum is wrong")
    env = found[1]
    if len(sys.argv) == 2:
        print("\n".join(f"{k}={v}" for k, v in env.items()))
    else:
        env.update(a.split("=", 1) for a in sys.argv[2:])
        file.write_bytes(pack(env))
