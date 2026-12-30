#!/usr/bin/env python3
"""Make the start-up picture fit in its partition.

  bootlogo.py KERNEL-TOOLS-FOLDER

The Debian picture is stored with 32 bits per pixel, which makes its partition
image 2.5 MB. Creality's layout has room for 2 MB and uses 24 bits. This takes
Creality's partition image and puts the Debian picture in it, in the same
24-bit form, so nothing else in the image changes.
"""
import pathlib
import struct
import sys

WIDTH, HEIGHT = 1024, 600


def picture(image):
    """Where the picture starts, where its pixels start, and bits per pixel."""
    at = image.index(b"BM", 40000)
    pixels, _, width, height, _, bits = struct.unpack_from("<IIiiHH", image, at + 10)
    if (width, height) != (WIDTH, HEIGHT):
        sys.exit(f"Unexpected picture size: {width}x{height}")
    return at, at + pixels, bits


folder = pathlib.Path(sys.argv[1])
debian = (folder / "boot-resource.fex").read_bytes()
target = bytearray((folder / "boot-resource1.fex").read_bytes())
_, source, bits = picture(debian)
_, place, wanted = picture(target)
if (bits, wanted) != (32, 24):
    sys.exit(f"Unexpected colours: {bits} and {wanted} bits")
raw = debian[source:source + WIDTH * HEIGHT * 4]
small = bytearray(WIDTH * HEIGHT * 3)
for channel in range(3):
    small[channel::3] = raw[channel::4]
target[place:place + len(small)] = small
for name in ("boot-resource.fex", "boot-resource1.fex"):
    (folder / name).write_bytes(target)
print(f"Start-up picture: {len(debian)} -> {len(target)} bytes")
