#!/bin/bash
# Collects the files for the releases page and writes the release notes.
# Usage: image/release.sh VERSION FOLDER
set -euo pipefail
version=${1:?version}
out=$(readlink -f "${2:?folder}")
image=sonicpad-debian-$version.img
docs=https://github.com/${GITHUB_REPOSITORY:?}/blob/v$version/docs
mkdir -p "$out/release"
cd "$out"

sha256sum "$image" > release/SHA256SUMS         # for after unzipping
(cd "$out" && zip -q -1 "release/$image.zip" "$image")
cp "sonicpad-debian-update-$version.tar" printer-firmware/*.bin release/
cp debian-packages.txt "release/debian-packages-$version.txt"
cp python-packages.txt "release/python-packages-$version.txt"
cp versions.txt "release/versions-$version.txt"
(cd release && sha256sum -- *.zip *.tar *.bin *.txt) >> release/SHA256SUMS

value() { sed -n "s/^$1=//p" versions.txt; }
{
    if [[ $version == *test* ]]; then
        echo "**Test version.** It has passed the tests in an emulated pad. It has not been tried on a real Sonic Pad yet. Only use it if you know how to put Creality's system back."
        echo
    fi
    cat <<EOF
| File | For |
|---|---|
| \`$image.zip\` | a new installation over USB: [install guide]($docs/install.md) |
| \`sonicpad-debian-update-$version.tar\` | a pad that already runs this system: [update guide]($docs/updating.md) |
| \`creality-….bin\` | the Klipper firmware for the printer itself: [printer guide]($docs/printer-board.md) |
| \`SHA256SUMS\` | checking your download |

First login: \`sonic\`, password \`pad\`. Change the password straight away.

Contents: Klipper $(value KLIPPER_VERSION), Moonraker $(value MOONRAKER_VERSION), Fluidd $(value FLUIDD_VERSION), Mainsail $(value MAINSAIL_VERSION), HelixScreen $(value HELIXSCREEN_VERSION), KlipperScreen $(value KLIPPERSCREEN_VERSION), Debian 12 with the updates of $(value BUILT).
EOF
} > notes.md
cat notes.md release/SHA256SUMS; ls -lh release
