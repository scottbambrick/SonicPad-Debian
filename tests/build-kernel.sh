#!/bin/bash
# Builds the kernel for the emulated pad: the same version and the same options
# as the pad's own kernel, plus drivers for the emulated hardware.
# The pad's kernel itself cannot run here, because it needs Allwinner's chip.
# Usage: tests/build-kernel.sh OUTPUT-FILE
set -euo pipefail
version=4.9.191
out=$(readlink -m "${1:?output file}")
here=$(dirname "$(readlink -f "$0")")
work=$(mktemp -d)
cd "$work"

curl -fsSLO --retry 3 "https://cdn.kernel.org/pub/linux/kernel/v4.x/linux-$version.tar.xz"
curl -fsSL --retry 3 https://cdn.kernel.org/pub/linux/kernel/v4.x/sha256sums.asc |
    grep " linux-$version.tar.xz\$" | sha256sum -c
tar -xf "linux-$version.tar.xz"

# The pad's kernel carries its own list of options.
mkdir kit
tar -xzf "$here/../src/archives/kernel_tools.tar.gz" -C kit
gunzip -c kit/Image.gz > kit/Image
"linux-$version/scripts/extract-ikconfig" kit/Image > pad.config
grep -q '^CONFIG_OVERLAY_FS=y' pad.config

cd "linux-$version"
export ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-9
cat ../pad.config "$here/kernel-extra.config" > .config
make CC=$CC HOSTCFLAGS="-fcommon -O2" olddefconfig > /dev/null
while read -r line; do
    grep -qxF "$line" .config || { echo "The kernel refused: $line" >&2; exit 1; }
done < <(grep -E '^(CONFIG|# CONFIG)' "$here/kernel-extra.config")
make CC=$CC HOSTCFLAGS="-fcommon -O2" KCFLAGS=-w -j"$(nproc)" Image > ../build.log 2>&1 ||
    { grep -E 'error|Error' ../build.log | head -n 30; tail -n 15 ../build.log; exit 1; }
cp arch/arm64/boot/Image "$out"

# The options our system depends on must be the same as on the pad.
same='NAMESPACES|SECCOMP|FHANDLE|FANOTIFY|AUTOFS4_FS|BLK_DEV_LOOP|SQUASHFS|SQUASHFS_XZ|SQUASHFS_ZLIB|SQUASHFS_XATTR|OVERLAY_FS|EXT4_FS|EXT4_FS_POSIX_ACL|TMPFS|TMPFS_XATTR|CGROUPS|CGROUP_SCHED'
diff <(grep -wE "CONFIG_($same)" ../pad.config | sort) <(grep -wE "CONFIG_($same)" .config | sort)
echo "File system and container options are the same as on the pad"
