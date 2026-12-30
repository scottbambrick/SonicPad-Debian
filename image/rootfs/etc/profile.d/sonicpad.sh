# shellcheck shell=sh
# Shown after logging in over SSH
if [ -t 1 ]; then
    echo "Sonic Pad Debian $(sed -n 's/^VERSION=//p' /etc/sonicpad-release)."
    echo "Changes to the system are gone after a restart. Your printer files and settings are kept."
    [ ! -e /etc/sonicpad-default-password ] ||
        echo "WARNING: the password is still the public default. Change it now with: passwd"
fi
