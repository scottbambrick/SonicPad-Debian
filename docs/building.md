# Build it yourself

## On GitHub

This is the easiest way and costs nothing for a public copy.

1. Fork this repository and turn on **Actions**.
2. Make your change on a new branch.
3. Open the **Actions** tab. After about half an hour the image is under **Artifacts**.

To publish a version, push a tag such as `v2027.1`. GitHub builds and tests it again. It goes on your releases page only if every test passes. A tag with `test` in its name is marked as a test version.

## On your own computers

The build has two steps, because Allwinner's packing program only runs on Intel or AMD computers.

1. On a 64-bit **ARM** machine with Ubuntu 24.04:

   ```
   sudo apt install mmdebstrap debian-archive-keyring squashfs-tools unzip rsync
   sudo image/build-rootfs.sh my-version out
   ```

2. Copy `out` to an **Intel or AMD** machine with Linux and 32-bit support:

   ```
   sudo dpkg --add-architecture i386 && sudo apt update
   sudo apt install libc6:i386 libstdc++6:i386 zlib1g:i386
   image/make-image.sh my-version out
   ```

## Where things are

| Folder | Contents |
|---|---|
| `image/versions.env` | The version of every program |
| `image/build-rootfs.sh` | Builds the system |
| `image/make-image.sh` | Packs it for flashing and updating |
| `image/release.sh` | Collects the files for the releases page |
| `image/rootfs/` | Our own files, copied onto the system as they are |
| `image/printer-firmware/` | Settings for each printer board |
| `image/tools/` | Flashing tables, boot settings and image check |
| `tests/` | The emulated pad and its tests |
| `src/` | The original project. We use its kernel, drivers and flashing tools, and leave the rest unchanged so its improvements are easy to bring in |

## Common changes

- **A newer version of a program:** change its version and commit or checksum in `versions.env`.
- **An extra Debian package:** add it to `packages` in `build-rootfs.sh`. The compressed system must stay under 512 MB.
- **A setting that must survive a restart:** add its path to `KEEP` in `common.sh`.

Everything from GitHub is fixed to one exact version. Debian's packages are the newest at the moment of building, so that security updates are included. Debian's signatures are checked. The lists `debian-packages.txt` and `python-packages.txt` with each release say what went in.

## Before you publish your own image

Do not build in your Wi-Fi password, SSH keys or printer settings. Add them on the pad after flashing.
