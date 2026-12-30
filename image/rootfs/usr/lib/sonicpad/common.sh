# Shared by the sonicpad scripts.
# shellcheck shell=sh disable=SC2034
STATE=/persist/sonicpad-debian      # settings that survive an update
DATA=/data/sonicpad-debian          # printer files
PRINTER_DATA=$DATA/printer_data
OWNER=sonic
TRIAL=$STATE/trial                  # exists while an update is on trial

# Settings kept between restarts, as paths from the root
KEEP="etc/hostname etc/machine-id etc/localtime etc/timezone etc/wifi/xr_wifi.conf
      etc/ssh/ssh_host_ed25519_key etc/ssh/ssh_host_ed25519_key.pub
      etc/ssh/ssh_host_rsa_key etc/ssh/ssh_host_rsa_key.pub
      home/$OWNER/.ssh/authorized_keys"

log() { echo "<4>sonicpad: $*" > /dev/kmsg 2>/dev/null || echo "sonicpad: $*"; }

partition() {
    for u in /sys/class/block/*/uevent; do
        if grep -qx "PARTNAME=$1" "$u"; then
            echo "/dev/$(sed -n 's/^DEVNAME=//p' "$u")"
            return 0
        fi
    done
    return 1
}

# A or B: the slot this system was started from
current_slot() {
    root=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^root=//p')
    sed -n 's/^PARTNAME=rootfs\([AB]\)$/\1/p' "/sys/class/block/${root#/dev/}/uevent" 2>/dev/null
}

other_slot() { [ "$(current_slot)" = A ] && echo B || echo A; }

# Which slot the boot loader starts next
next_slot() { fw_printenv root_partition 2>/dev/null | sed -n 's/^root_partition=rootfs//p'; }

set_next_slot() {
    # Debian's fw_setenv wants name=value and skips other lines without a word
    printf 'boot_partition=boot%s\nroot_partition=rootfs%s\nsystemAB_next=%s\n' "$1" "$1" "$1" > /run/sonicpad-env
    fw_setenv -s /run/sonicpad-env && sync && [ "$(next_slot)" = "$1" ]
}

# write_atomic FILE: replace FILE with stdin; after a power cut either the old
# or the new version is there, never half of it
write_atomic() {
    cat > "$1.new" && sync "$1.new" && mv -f "$1.new" "$1" && sync "$(dirname "$1")"
}

# setting NAME DEFAULT OTHER: the choice made in sonicpad.conf. Anything that is
# not exactly one of the two gives the default, so a typing error does no harm.
setting() {
    choice=$(sed -n "s/^[[:space:]]*$1[[:space:]]*[:=][[:space:]]*\([A-Za-z]*\).*/\1/p" \
        "$PRINTER_DATA/config/sonicpad.conf" 2>/dev/null | tail -n 1 | tr A-Z a-z)
    [ "$choice" = "$3" ] || choice=$2
    echo "$choice"
}
web_page() { setting web fluidd mainsail; }
# The name of the service. KlipperScreen has capitals, as Moonraker expects.
touchscreen() { setting touchscreen helixscreen klipperscreen | sed 's/klippers/KlipperS/'; }
