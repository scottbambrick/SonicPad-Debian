#!/usr/bin/env python3
"""Write the storage tables that Allwinner's flashing tool needs.

The tool that normally makes these files is not in this repository, so the
format was worked out from the files that are. `--self-test` rebuilds the
tables shipped in kernel_tools.tar.gz and checks that every byte matches.

Four files are written:
  sys_partition_for_dragon.fex  the layout as text, read by the packer
  sunxi_mbr.fex                 the partition table (four copies)
  dlinfo.fex                    which file goes into which partition
  sunxi_gpt.fex                 the same table in GPT form
"""
import argparse
import pathlib
import struct
import sys
import uuid
import zlib

# name, size in 512-byte sectors (0 = the rest of the storage), file to flash.
# This is the layout Creality's own firmware uses, in the same order.
LAYOUT = [
    ("boot-resource", 4096, "boot-resource.fex"),
    ("boot-resource1", 4096, "boot-resource1.fex"),
    ("env", 1024, "env.fex"),
    ("env-redund", 1024, "env.fex"),
    ("bootA", 30720, "boot.fex"),
    ("bootB", 30720, None),
    ("rootfsA", 1048576, "rootfs.fex"),
    ("rootfsB", 1048576, None),
    ("rootfs_data", 614400, "settings.fex"),
    ("private", 1024, None),
    ("pstore", 2048, None),
    ("UDISK", 0, None),
]

# The layout in kernel_tools.tar.gz, only used by the self-test.
UPSTREAM_LAYOUT = [
    ("boot-resource", 8192, "boot-resource.fex"),
    ("env", 1024, "env.fex"),
    ("env-redund", 1024, "env.fex"),
    ("bootA", 61440, "boot.fex"),
    ("rootfs", 14542431, "rootfs.fex"),
    ("UDISK", 0, None),
]

FIRST_SECTOR = 1024     # partitions start here, counted from the table
RESERVED = 40960        # the boot loader adds this when it writes the storage
USER_TYPE = 0x8000


def crc(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def placed(layout):
    """Yield (name, first sector, size, file)."""
    at = FIRST_SECTOR
    for name, size, file in layout:
        yield name, at, size, file
        at += size


def mbr(layout):
    out = b""
    for copy in range(4):
        body = struct.pack("<I8sIIII", 0x200, b"softw411", 4, copy, len(layout), 0)
        for name, at, size, _ in placed(layout):
            last = size == 0
            body += struct.pack(
                "<IIII16s16sIIII", 0, at, 0, size, b"DISK", name.encode(),
                0 if last else USER_TYPE, 0, 0, 0)
            body += (b"\0\x80" if last else b"").ljust(64, b"\0")
        body = body.ljust(16384 - 4, b"\0")
        out += struct.pack("<I", crc(body)) + body
    return out


def file_id(name):
    return name.upper().replace(".", "_").ljust(16, "0")[:16]


def dlinfo(layout):
    files = [p for p in placed(layout) if p[3]]
    body = struct.pack("<I8sI12s", 0x200, b"softw411", len(files), b"")
    for name, at, size, file in files:
        ident = file_id(file)
        body += struct.pack("<16sIIII16s16sII", name.encode(), 0, at, 0, size,
                            ident.encode(), ("V" + ident)[:16].encode(), 0, 1)
    body = body.ljust(16384 - 4, b"\0")
    return struct.pack("<I", crc(body)) + body


def gpt(layout):
    kind = uuid.UUID("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7").bytes_le
    disk = bytes.fromhex("88386fab9a562649966880941dcb40bc")
    part = bytearray(uuid.UUID("a0085546-4166-744a-a353-fca9272b8e45").bytes_le)
    entries = b""
    for name, at, size, _ in placed(layout):
        attributes = 0x8000 << 48 | ((1 << 45) if size else 0)
        entries += struct.pack("<16s16sQQQ72s", kind, bytes(part), at,
                               at + (size or 16) - 1, attributes,
                               name.encode("utf-16le"))
        part[15] += 1
    end = max(at for _, at, size, _ in placed(layout) if size == 0)

    def header(check):
        return struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92,
                           check, 0, 1, end - FIRST_SECTOR + 10, FIRST_SECTOR,
                           end - FIRST_SECTOR + 10, disk, 2, len(layout), 128,
                           crc(entries))
    protective = bytes(446) + bytes.fromhex(
        "00000200eeffffff01000000ffffffff") + bytes(48) + b"\x55\xaa"
    out = protective + header(crc(header(0))).ljust(512, b"\0") + entries
    return out.ljust(max(8192, -(-len(out) // 512) * 512), b"\0")


def text(layout):
    out = ["[mbr]", "size = 512", "", "[partition_start]", ""]
    for name, _, size, file in placed(layout):
        if size == 0:       # the packer adds the last partition itself
            continue
        out += ["[partition]", f"    name         = {name}",
                f"    size         = {size}"]
        if file:
            out.append(f'    downloadfile = "{file}"')
        out += [f"    user_type    = 0x{USER_TYPE:x}", ""]
    return "\n".join(out) + "\n"


def self_test(folder):
    ok = True
    for name, made in (("sunxi_mbr.fex", mbr(UPSTREAM_LAYOUT)),
                       ("dlinfo.fex", dlinfo(UPSTREAM_LAYOUT)),
                       ("sunxi_gpt.fex", gpt(UPSTREAM_LAYOUT))):
        want = (folder / name).read_bytes()
        same = made == want
        ok &= same
        first = next((i for i, (a, b) in enumerate(zip(made, want)) if a != b), None)
        print(f"{name}: {'identical' if same else f'DIFFERENT (from byte {first}, sizes {len(made)}/{len(want)})'}")
    at = {n: (RESERVED + a, s) for n, a, s, _ in placed(LAYOUT)}
    for name, where in STOCK.items():
        if at[name] != where:
            ok = False
            print(f"{name}: {at[name]} should be {where}")
    print("Creality layout:", "matches" if ok else "check the lines above")
    return ok


def sizes_fit(folder):
    """No file may be bigger than its partition, or it damages the next one."""
    ok = True
    for name, size, file in LAYOUT:
        if file and (folder / file).stat().st_size > size * 512:
            print(f"{file} is too big for {name}: {(folder / file).stat().st_size} of {size * 512} bytes")
            ok = False
    return ok


# First sector and size of each partition on a pad running Creality's firmware.
STOCK = {
    "boot-resource": (41984, 4096), "boot-resource1": (46080, 4096),
    "env": (50176, 1024), "env-redund": (51200, 1024),
    "bootA": (52224, 30720), "bootB": (82944, 30720),
    "rootfsA": (113664, 1048576), "rootfsB": (1162240, 1048576),
    "rootfs_data": (2210816, 614400), "private": (2825216, 1024),
    "pstore": (2826240, 2048), "UDISK": (2828288, 0),
}

if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("folder", type=pathlib.Path,
                      help="the unpacked kernel_tools folder")
    args.add_argument("--self-test", action="store_true")
    args.add_argument("--check-sizes", action="store_true")
    args = args.parse_args()
    if args.check_sizes:
        sys.exit(0 if sizes_fit(args.folder) else 1)
    if args.self_test:
        sys.exit(0 if self_test(args.folder) else 1)
    (args.folder / "sys_partition_for_dragon.fex").write_text(text(LAYOUT))
    (args.folder / "sunxi_mbr.fex").write_bytes(mbr(LAYOUT))
    (args.folder / "dlinfo.fex").write_bytes(dlinfo(LAYOUT))
    (args.folder / "sunxi_gpt.fex").write_bytes(gpt(LAYOUT))
