#!/bin/bash
# Packs the finished system into the image for USB flashing and into the file
# for updates over the network. Needs a 64-bit Intel/AMD Linux machine with
# 32-bit support, because Allwinner's packing program is 32-bit Intel.
# Usage: image/make-image.sh VERSION FOLDER-WITH-rootfs.squashfs
set -euo pipefail

version=${1:?version}
out=$(readlink -f "${2:?folder}")
here=$(dirname "$(readlink -f "$0")")
kit=$(mktemp -d)
trap 'rm -rf "$kit"' EXIT

tar -xzf "$here/../src/archives/kernel_tools.tar.gz" -C "$kit"
python3 "$here/tools/flashtables.py" "$kit" --self-test
python3 "$here/tools/flashtables.py" "$kit"
python3 "$here/tools/bootlogo.py" "$kit"

# Boot loader settings: start slot A. It finds the partition by name.
python3 "$here/tools/bootenv.py" "$kit/env.fex" boot_partition=bootA \
    root_partition=rootfsA systemAB_next=A mmc_root=/dev/mmcblk0p7 "swu_version=$version"

rm -f "$kit/rootfs.fex" "$kit/boot.fex"
cp "$out/rootfs.squashfs" "$kit/rootfs.fex"
cp "$kit/images/boot.img" "$kit/boot.fex"
# Tells the first start that this pad was just flashed (see rootfs/usr/lib/sonicpad/init)
printf 'SONICPAD-FRESH-FLASH' > "$kit/settings.fex"
truncate -s 1M "$kit/settings.fex"

python3 "$here/tools/flashtables.py" "$kit" --check-sizes

(cd "$kit" && ./tools/dragon image.cfg sys_partition_for_dragon.fex) > "$out/packing.log" 2>&1 ||
    { tail -n 40 "$out/packing.log"; exit 1; }
image=$out/sonicpad-debian-$version.img
mv "$kit/tina_r818-sonic_lcd_uart0.img" "$image"
python3 "$here/tools/check-image.py" "$image" "$kit"

cp "$kit/images/boot.img" "$out/boot.img"
for f in sunxi_mbr.fex env.fex boot-resource.fex boot-resource1.fex settings.fex; do
    cp "$kit/$f" "$out/$f"          # the tests rebuild the pad's storage from these
done
{
    echo "DEVICE=creality-sonic-pad"
    echo "VERSION=$version"
    for f in boot.img rootfs.squashfs; do
        echo "SHA256 $f $(sha256sum < "$out/$f" | cut -d' ' -f1)"
    done
} > "$out/manifest"
tar -C "$out" -cf "$out/sonicpad-debian-update-$version.tar" manifest boot.img rootfs.squashfs
ls -lh "$image" "$out/sonicpad-debian-update-$version.tar"
