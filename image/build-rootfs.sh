#!/bin/bash
# Builds the system on a 64-bit ARM machine (GitHub has free ones).
# Usage: sudo image/build-rootfs.sh VERSION OUTPUT-FOLDER
#
# Two Debian systems are made. "builder" has all the compilers and does the
# work. "target" becomes the pad and only gets the results.
set -euo pipefail

version=${1:?version}
mkdir -p "${2:?output folder}"
out=$(readlink -f "$2")
here=$(dirname "$(readlink -f "$0")")
# shellcheck source=versions.env
source "$here/versions.env"
work=$(mktemp -d /var/tmp/sonicpad.XXXXXX)
builder=$work/builder target=$work/target
H=home/sonic

[ "$(id -u)" = 0 ] || { echo "Run as root" >&2; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo "Needs a 64-bit ARM machine" >&2; exit 1; }

step() { echo; echo "=== $* ($(date +%T))"; }
run() { chroot "$1" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 "${@:2}"; }
unmount() {
    for m in "$builder" "$target"; do
        umount -l "$m/proc" "$m/dev" 2>/dev/null || true
    done
}
trap unmount EXIT

# Packages are only accepted with Debian's own signature
keys='[signed-by=/usr/share/keyrings/debian-archive-keyring.gpg]'
mirrors=(
    "deb $keys http://deb.debian.org/debian $DEBIAN main"
    "deb $keys http://deb.debian.org/debian $DEBIAN-updates main"
    "deb $keys http://security.debian.org/debian-security $DEBIAN-security main"
)
# Packages on the pad, with the reason they are there
packages=(
    systemd systemd-sysv systemd-timesyncd udev dbus polkitd kmod tzdata  # the basics
    haveged                                                       # random numbers, the pad has no source
    e2fsprogs libubootenv-tool                                    # storage, choice of slot
    network-manager wpasupplicant iw iproute2 iputils-ping avahi-daemon   # network
    openssh-server sudo                                           # remote access
    python3 nginx-light ffmpeg curl wget ca-certificates          # printing software
    usbutils v4l-utils procps less nano rsync htop tmux           # finding problems
    libsodium23 libopenjp2-7 libjpeg62-turbo libbsd0              # Moonraker, camera
    libevent-2.1-7 libevent-pthreads-2.1-7
    libconfig9 libnice10 libsrtp2-1 libusrsctp2 libjansson4       # Obico video
    libdrm2 libgbm1 libegl1 libgles2 libinput10 libasound2 libusb-1.0-0  # touchscreen
    xinit xserver-xorg-core xserver-xorg-legacy xserver-xorg-video-fbdev  # KlipperScreen
    xserver-xorg-input-libinput x11-xserver-utils libgirepository-1.0-1
    gir1.2-gtk-3.0 gir1.2-nm-1.0 librsvg2-common fonts-dejavu-core libmpv2
)
slim=(
    --dpkgopt='path-exclude=/usr/share/doc/*' --dpkgopt='path-include=/usr/share/doc/*/copyright'
    --dpkgopt='path-exclude=/usr/share/man/*' --dpkgopt='path-exclude=/usr/share/info/*'
    --dpkgopt='path-exclude=/usr/share/locale/*' --dpkgopt='path-exclude=/usr/share/lintian/*'
)
tools=(git ca-certificates curl python3-dev python3-venv libffi-dev libsodium-dev
    libgirepository1.0-dev libcairo2-dev libsystemd-dev
    libjpeg-dev zlib1g-dev libevent-dev libbsd-dev pkg-config
    gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-arm-none-eabi)
join() { local IFS=,; echo "$*"; }

step "Two Debian systems"
mmdebstrap --variant=buildd --include="$(join "${tools[@]}")" \
    "$DEBIAN" "$builder" "${mirrors[@]}" > "$out/builder.log" 2>&1 &
pid=$!
mmdebstrap --variant=minbase --include="$(join "${packages[@]}")" "${slim[@]}" \
    --aptopt='Apt::Install-Recommends "false"' "$DEBIAN" "$target" "${mirrors[@]}" \
    > "$out/target.log" 2>&1 || { tail -n 60 "$out/target.log"; exit 1; }
wait $pid || { tail -n 40 "$out/builder.log"; exit 1; }
for m in "$builder" "$target"; do
    mount -t proc proc "$m/proc"
    mount --bind /dev "$m/dev"
done
cp /etc/resolv.conf "$builder/etc/resolv.conf"

step "Downloads"
run "$builder" useradd -m -u 1000 -s /bin/bash sonic
fetch() {   # fetch REPO COMMIT FOLDER: exactly that commit, nothing else
    run "$builder" git init -q "/$H/$3"
    run "$builder" git -C "/$H/$3" fetch -q --depth 1 "$1" "$2"
    run "$builder" git -C "/$H/$3" checkout -q FETCH_HEAD
    [ "$(run "$builder" git -C "/$H/$3" rev-parse HEAD)" = "$2" ]
}
fetch "$KLIPPER_REPO" "$KLIPPER_COMMIT" klipper
run "$builder" git -C "/$H/klipper" tag "$KLIPPER_VERSION"    # so every part reports the same version
fetch "$MOONRAKER_REPO" "$MOONRAKER_COMMIT" moonraker
fetch "$CROWSNEST_REPO" "$CROWSNEST_COMMIT" crowsnest
fetch "$USTREAMER_REPO" "$USTREAMER_COMMIT" ustreamer
fetch "$TIMELAPSE_REPO" "$TIMELAPSE_COMMIT" timelapse
fetch "$OBICO_REPO" "$OBICO_COMMIT" moonraker-obico
fetch "$FLUIDD_CONFIG_REPO" "$FLUIDD_CONFIG_COMMIT" fluidd-config
fetch "$MAINSAIL_CONFIG_REPO" "$MAINSAIL_CONFIG_COMMIT" mainsail-config
fetch "$KLIPPERSCREEN_REPO" "$KLIPPERSCREEN_COMMIT" KlipperScreen
fetch "$MOBILERAKER_REPO" "$MOBILERAKER_COMMIT" mobileraker_companion
archive() { # archive URL SHA256 FOLDER
    curl -fsSL --retry 3 -o "$work/file.zip" "$1"
    echo "$2  $work/file.zip" | sha256sum -c --quiet
    mkdir -p "$3"
    unzip -q -o "$work/file.zip" -d "$3"
}
archive "https://github.com/fluidd-core/fluidd/releases/download/$FLUIDD_VERSION/fluidd.zip" \
    "$FLUIDD_SHA256" "$target/usr/share/fluidd"
archive "https://github.com/mainsail-crew/mainsail/releases/download/$MAINSAIL_VERSION/mainsail.zip" \
    "$MAINSAIL_SHA256" "$target/usr/share/mainsail"
archive "https://github.com/prestonbrown/helixscreen/releases/download/$HELIXSCREEN_VERSION/helixscreen-pi.zip" \
    "$HELIXSCREEN_SHA256" "$work/helixscreen"

step "Python programs"
venv() {    # venv FOLDER REQUIREMENTS...
    run "$builder" python3 -m venv "/$H/$1"
    run "$builder" "/$H/$1/bin/pip" install -q --no-cache-dir --upgrade pip wheel 'setuptools<81'
    run "$builder" "/$H/$1/bin/pip" install -q --no-cache-dir "${@:2}"
}
venv klippy-env -r "/$H/klipper/scripts/klippy-requirements.txt" 'numpy<2' &
klippy=$!
venv moonraker-env -r "/$H/moonraker/scripts/moonraker-requirements.txt" &
moonraker=$!
venv moonraker-obico-env -r "/$H/moonraker-obico/requirements.txt" &
obico=$!
venv KlipperScreen-env -r "/$H/KlipperScreen/scripts/KlipperScreen-requirements.txt" &
klipperscreen=$!
venv mobileraker-env -r "/$H/mobileraker_companion/scripts/mobileraker-requirements.txt" &
mobileraker=$!
wait $klippy; wait $moonraker; wait $obico; wait $klipperscreen; wait $mobileraker
envs=(klippy-env moonraker-env moonraker-obico-env KlipperScreen-env mobileraker-env)
for e in "${envs[@]}"; do
    { echo "# $e"; run "$builder" "/$H/$e/bin/pip" list --format=freeze; echo; } >> "$out/python-packages.txt"
done

step "Compiling"
run "$builder" /bin/sh -ec "
    cd /$H/klipper
    /$H/klippy-env/bin/python klippy/chelper/__init__.py
    test -s klippy/chelper/c_helper.so
    make -C /$H/ustreamer -j4 > /dev/null
"
mkdir -p "$builder/tmp/brightness" "$out/printer-firmware"
cp "$here"/../src/scripts/resources/brightness/* "$builder/tmp/brightness/"
run "$builder" gcc -O2 -s -o /tmp/brightness/brightness /tmp/brightness/brightness.c
# Klipper's helper for the accelerometer, from the same source as Klipper itself
run "$builder" /bin/sh -ec "
    mkdir /tmp/helper
    echo CONFIG_MACH_LINUX=y > /tmp/helper/config
    make='make -C /$H/klipper KCONFIG_CONFIG=/tmp/helper/config OUT=/tmp/helper/'
    \$make olddefconfig > /dev/null
    \$make -j4 > /tmp/helper/log 2>&1 || { tail -n 30 /tmp/helper/log; exit 1; }
    grep -qx CONFIG_MACH_LINUX=y /tmp/helper/config
"
for cfg in "$here"/printer-firmware/*.config; do
    name=$(basename "$cfg" .config)
    # Every printer gets its own output folder
    run "$builder" mkdir -p "/tmp/$name"
    cp "$cfg" "$builder/tmp/$name/config"
    make="make -C /$H/klipper KCONFIG_CONFIG=/tmp/$name/config OUT=/tmp/$name/"
    run "$builder" /bin/sh -ec "$make olddefconfig > /dev/null
        $make -j4 > /tmp/$name/log 2>&1 || { tail -n 30 /tmp/$name/log; exit 1; }"
    while read -r line; do      # every choice in our file must have survived
        grep -qxF "$line" "$builder/tmp/$name/config" || { echo "Klipper refused: $line" >&2; exit 1; }
    done < <(grep '^CONFIG' "$cfg")
    cp "$builder/tmp/$name/klipper.bin" "$out/printer-firmware/$name-$KLIPPER_VERSION.bin"
done

step "Putting the pad's system together"
run "$target" groupadd -f moonraker-admin
run "$target" useradd -m -u 1000 -s /bin/bash \
    -G sudo,dialout,tty,video,render,input,audio,netdev,plugdev,systemd-journal,moonraker-admin sonic
echo 'sonic:pad' | run "$target" chpasswd
run "$builder" git -C "/$H/klipper" describe --always --tags --long > "$builder/$H/klipper/klippy/.version"
grep -q "^$KLIPPER_VERSION-0-g" "$builder/$H/klipper/klippy/.version"
echo "__version__ = \"$MOONRAKER_VERSION\"" > "$builder/$H/moonraker/moonraker/__version__.py"
own_version() {     # own_version FILE VERSION: these ask git for it, which the pad does not have
    sed -i "s/^def get_software_version():/&\n    return \"$2\"/" "$builder/$H/$1"
    grep -qF "return \"$2\"" "$builder/$H/$1"
}
own_version KlipperScreen/ks_includes/functions.py "$KLIPPERSCREEN_VERSION"
own_version mobileraker_companion/mobileraker/util/functions.py "$MOBILERAKER_VERSION"
cp "$builder/$H/timelapse/component/timelapse.py" "$builder/$H/moonraker/moonraker/components/"
# Obico only knows Raspberry Pi and Makerbase boards. The 64-bit Debian 12
# files for the Pi also work here, so only those are copied.
janus=/moonraker_obico/bin/janus/precomplied
rsync -a --include="$janus/rpi.debian.12.64-bit/***" --exclude="$janus/*" --exclude=.git \
    "$builder/$H/moonraker-obico/" "$target/$H/moonraker-obico/"
ln -s rpi.debian.12.64-bit "$target/$H/moonraker-obico$janus/NA.debian.12.64-bit"
test -x "$target/$H/moonraker-obico$janus/NA.debian.12.64-bit/bin/janus"
rsync -a --exclude=.git --exclude=/klipper/{src,lib,out,test} \
    --exclude=/{moonraker,KlipperScreen,mobileraker_companion}/{docs,tests,assets,.github} \
    "$builder/$H"/{klipper,moonraker,crowsnest,KlipperScreen,mobileraker_companion} "$target/$H/"
# Crowsnest asks git for its version and stops if git is missing. The image has no git.
version_file=$target/$H/crowsnest/crowsnest/logging_helper.py
sed -i "s/\"git describe --always --tags\"/\"echo ${CROWSNEST_COMMIT:0:12}\"/" "$version_file"
grep -q "\"echo ${CROWSNEST_COMMIT:0:12}\"" "$version_file"
site='lib/python3*/site-packages'
for e in "${envs[@]}"; do
    rsync -a --exclude="/$e/$site"/{pip,wheel}{,-*} --exclude=/klippy-env/"$site"/numpy/**/tests \
        "$builder/$H/$e" "$target/$H/"
done
install -m 755 -s "$builder/$H/ustreamer/ustreamer" "$target/usr/bin/ustreamer"
install -m 755 "$builder/tmp/brightness/brightness" "$target/usr/bin/brightness"
install -m 755 -s "$builder/tmp/helper/klipper.elf" "$target/usr/bin/klipper_mcu"
helix=$(dirname "$(find "$work/helixscreen" -maxdepth 3 -type d -name bin | head -n 1)")
cp -a "$helix" "$target/$H/helixscreen"
chmod 755 "$target/$H/helixscreen/bin"/*

step "Our own files"
rsync -a --chown=root:root --chmod=D755,F644 "$here/rootfs/" "$target/"
cp "$builder/$H/timelapse/klipper_macro/timelapse.cfg" "$builder/$H/fluidd-config/fluidd.cfg" \
    "$builder/$H/mainsail-config/mainsail.cfg" \
    "$target/usr/share/sonicpad/config/"
chmod 755 "$target"/usr/lib/sonicpad/{init,prepare,save,confirm,keys,usb,choose,plugins,klipperscreen} "$target"/usr/sbin/sonicpad-update
rsync -a --chown=root:root "$here/../src/base_rootfs/lib/"{firmware,modules} "$target/usr/lib/"
run "$target" depmod 4.9.191
mkdir -p "$target"/{persist,data,rom} "$target/$H"/{printer_data,.cache,.ssh} "$target/etc/wifi" \
    "$target/etc/NetworkManager/system-connections" "$target/var/lib/systemd/timesync"
chmod 700 "$target/$H/.ssh"
echo sonicpad > "$target/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 sonicpad\n::1 localhost ip6-localhost ip6-loopback\n' > "$target/etc/hosts"
: > "$target/etc/fstab"
ln -sf /run/NetworkManager/resolv.conf "$target/etc/resolv.conf"
ln -sf /usr/share/zoneinfo/Etc/UTC "$target/etc/localtime"
ln -sf /usr/lib/sonicpad/init "$target/usr/sbin/init"
ln -sf ../sites-available/sonicpad "$target/etc/nginx/sites-enabled/default"
run "$target" getent shadow sonic | cut -d: -f2 > "$target/usr/share/sonicpad/default-password"
chmod 600 "$target/usr/share/sonicpad/default-password"
run "$target" systemctl enable klipper klipper_mcu moonraker crowsnest moonraker-obico mobileraker nginx \
    ssh NetworkManager systemd-timesyncd avahi-daemon \
    haveged sonicpad-keys sonicpad-hardware sonicpad-save.path sonicpad-confirm \
    sonicpad-choose.service sonicpad-choose.path
# Nothing to do on a read-only system, or not possible with this kernel
run "$target" systemctl mask apt-daily.timer apt-daily-upgrade.timer dpkg-db-backup.timer \
    e2scrub_all.timer e2scrub_reap.service systemd-pstore.service \
    NetworkManager-wait-online.service getty@tty1.service fstrim.timer 2>/dev/null
run "$target" nginx -t

# A C preprocessor of 28 MB that only comes along for a tool nobody uses here
rm -f "$target"/usr/lib/gcc/aarch64-linux-gnu/*/cc1

step "Checks"
missing=0
while read -r f; do
    file -b "$f" | grep -q 'ELF.*aarch64' || continue
    lost=$(run "$target" ldd "/${f#"$target"/}" 2>/dev/null | grep 'not found' || true)
    [ -z "$lost" ] || { echo "${f#"$target"}: $lost"; missing=1; }
done < <(find "$target/$H/helixscreen/bin" "$target/usr/bin/ustreamer" "$target/usr/bin/brightness" "$target/usr/bin/klipper_mcu" -type f)
[ $missing = 0 ] || { echo "Libraries are missing" >&2; exit 1; }
run "$target" /$H/klippy-env/bin/python -c 'import greenlet, cffi, jinja2, serial, can, numpy'
run "$target" /$H/moonraker-env/bin/python -c 'import tornado, PIL, streaming_form_data, libnacl.sign, dbus_fast'
run "$target" /$H/moonraker-obico-env/bin/python -c 'import flask, sentry_sdk, bson'
run "$target" /$H/mobileraker-env/bin/python -c 'import coloredlogs, requests, websockets, PIL, dateutil'
run "$target" /$H/KlipperScreen-env/bin/python -W ignore -c '
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("NM", "1.0")
from gi.repository import Gtk, GdkPixbuf, Pango, NM
import cairo, jinja2, mpv, psutil, requests, sdbus_async.networkmanager, websocket'

step "Finishing"
run "$target" python3 -m compileall -q /usr/lib/python3 /$H || true
chown -R 1000:1000 "$target/$H"
run "$target" dpkg-query -W -f '${Package} ${Version}\n' > "$out/debian-packages.txt"
{
    echo "VERSION=$version"
    echo "BUILT=$(date -u +%F)"
    grep -E '^[A-Z]+_(VERSION|COMMIT)=' "$here/versions.env"
} > "$target/etc/sonicpad-release"
cp "$target/etc/sonicpad-release" "$out/versions.txt"
: > "$target/etc/machine-id"        # every pad makes its own
mkdir -p "$target/var/log/nginx"
unmount
trap - EXIT
echo "Largest folders (MB):"; du -xm "$target" --max-depth=4 | sort -rn | head -n 25 || true

step "Compressing"
# The pad's kernel can only read xz. Folders whose contents every pad makes
# itself, or nobody needs, are left out here.
mksquashfs "$target" "$out/rootfs.squashfs" -comp xz -b 128K -Xbcj arm \
    -noappend -no-progress -no-xattrs -wildcards \
    -e 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*' 'boot/*' 'etc/ssh/ssh_host_*' \
    'var/lib/apt/lists/*' 'var/cache/apt/*' 'var/log/*.log' 'var/log/apt/*' \
    'root/.cache' 'home/sonic/.cache/*' | tail -n 3
size=$(stat -c %s "$out/rootfs.squashfs")
echo "System: $((size / 1048576)) of 512 MB"
[ "$size" -le $((512 * 1048576)) ] || { echo "Too big for its slot" >&2; exit 1; }
