# How it works

## Storage

The image uses the same storage layout as Creality's firmware. The pad's boot loader already knows how to switch between the two systems, and this layout is known to work on the device.

| Partition | Size | Use |
|---|---|---|
| `boot-resource`, `boot-resource1` | 2 MB each | Start-up picture |
| `env`, `env-redund` | 0.5 MB each | Boot loader settings, in two copies |
| `bootA`, `bootB` | 15 MB each | Kernel for each slot |
| `rootfsA`, `rootfsB` | 512 MB each | System for each slot, read-only |
| `rootfs_data` | 300 MB | Settings, shown as `/persist` |
| `private`, `pstore` | small | Not used |
| `UDISK` | the rest, about 5.9 GB | Printer files, shown as `/data` |

The systems are compressed with squashfs, a format that cannot be written to. A power cut cannot damage them, because nothing writes there except an update to the slot that is not in use.

## Starting

1. The boot loader reads its settings and starts the kernel from slot A or B.
2. [`init`](../image/rootfs/usr/lib/sonicpad/init) runs first. It puts a layer in memory on top of the read-only system, so that programs can write wherever they expect to. It then checks and opens the two storage areas.
3. [`prepare`](../image/rootfs/usr/lib/sonicpad/prepare) puts your saved settings back and connects `~/printer_data` and the Wi-Fi settings to the storage.
4. systemd takes over and starts everything else. [`choose`](../image/rootfs/usr/lib/sonicpad/choose) starts the web page and touchscreen program from `sonicpad.conf`.

If a storage area cannot be opened, the pad still starts and works from memory. It never formats a damaged files area by itself, except right after a USB flash.

## Saving settings

Everything in `~/printer_data` is written straight to the storage. A few system settings live elsewhere, such as the password and the name of the pad. When one of those changes, [`save`](../image/rootfs/usr/lib/sonicpad/save) copies it to `/persist`. It writes the new version next to the old one and then swaps them, so a power cut leaves either the old or the new version, never half a file.

The full list is `KEEP` in [`common.sh`](../image/rootfs/usr/lib/sonicpad/common.sh).

## Updating

[`sonicpad-update`](../image/rootfs/usr/sbin/sonicpad-update) writes the new system to the spare slot, reads it back and compares checksums. Only then does it change the boot loader's settings.

On its first start, the new system points the boot loader **back to the old slot** before doing anything else. Only after a minute without problems does [`confirm`](../image/rootfs/usr/lib/sonicpad/confirm) make the new slot permanent. So if the new system hangs or crashes on the way, the next start uses the old one.

## Things that are special about this pad

- **Wrong clock resolution.** The kernel tells Python that its clock ticks once every nine minutes. This breaks Moonraker's connections. A small correction in [`sitecustomize.py`](../image/rootfs/usr/lib/sonicpad/python/sitecustomize.py) fixes it. Teichoui found this problem and its cause.
- **No battery for the clock.** After a power cut the pad starts at the last time it knew, and corrects itself once it has a network.
- **An old kernel.** It lacks features that newer programs like to use, such as namespaces. That is why some security options of systemd have no effect here.
- **The CAM port** is set up as a device port at start. A service switches it over so that a camera works there.

## The flashing tables

Allwinner's packing program needs binary tables that describe the storage. The tool that makes them was not available, so [`flashtables.py`](../image/tools/flashtables.py) writes them. Before every build it proves itself in two ways: it reproduces the tables of the original project byte for byte, and its new layout must match the positions found on a pad with Creality's firmware.
