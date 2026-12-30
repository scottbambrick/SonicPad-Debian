#!/usr/bin/env python3
"""Check that a flashable image holds exactly the files that went into it.

  check-image.py IMAGE KERNEL-TOOLS-FOLDER
"""
import hashlib
import pathlib
import struct
import sys

MUST_HAVE = ["sunxi_mbr.fex", "dlinfo.fex", "boot-resource.fex", "boot-resource1.fex",
             "env.fex", "boot.fex", "rootfs.fex", "settings.fex", "u-boot.fex",
             "boot0_sdcard.fex", "fes1.fex", "boot_package.fex"]


def contents(image):
    head = image.read(1024)
    if head[:8] != b"IMAGEWTY":
        sys.exit("This is not a flashable image")
    count = struct.unpack_from("<I", head, 0x3C if head[8:12] == b"\0\3\0\0" else 0x38)[0]
    for i in range(count):
        image.seek(1024 * (i + 1))
        h = image.read(1024)
        name = h[36:292].split(b"\0")[0].decode()
        stored, _, original, _, offset = struct.unpack_from("<5I", h, 292)
        yield name, offset, original, stored


def digest(stream, size):
    h = hashlib.sha256()
    while size:
        block = stream.read(min(size, 1 << 20))
        if not block:
            return "too short"
        h.update(block)
        size -= len(block)
    return h.hexdigest()


folder = pathlib.Path(sys.argv[2])
with open(sys.argv[1], "rb") as image:
    found = {n: (o, s) for n, o, s, _ in contents(image)}
    bad = 0
    for name in MUST_HAVE:
        if name not in found:
            print(f"MISSING   {name}  (image has: {', '.join(sorted(found))})")
            bad = 1
            continue
        offset, size = found[name]
        source = folder / name
        image.seek(offset)
        same = size == source.stat().st_size
        if same:
            with open(source, "rb") as f:
                same = digest(image, size) == digest(f, size)
        print(f"{'ok       ' if same else 'DIFFERENT'} {name} ({size} bytes)")
        bad |= not same
sys.exit(bad)
