# Sonic Pad Debian, read-only edition

A replacement system for the **Creality Sonic Pad**. It runs standard Klipper on Debian 12, and it is built so that switching the pad off at the wall does no harm.

> **Status: test version.** It passes its tests in an emulated pad. It has not run on a real Sonic Pad yet. Until that changes, only use it if you are comfortable going back to Creality's firmware over USB.

![The first screen: choosing a language](docs/images/touchscreen.png)

*The first screen, as drawn in the emulated pad.*

## What you get

| Part | Program |
|---|---|
| Printer control | [Klipper](https://www.klipper3d.org/) and [Moonraker](https://moonraker.readthedocs.io/) |
| Touchscreen | [HelixScreen](https://github.com/prestonbrown/helixscreen) or [KlipperScreen](https://klipperscreen.readthedocs.io/) |
| Web page | [Fluidd](https://docs.fluidd.xyz/) or [Mainsail](https://docs.mainsail.xyz/), at the pad's own address |
| Printing from a USB stick | HelixScreen, which copies the file to the pad first |
| Camera | [Crowsnest](https://docs.mainsail.xyz/crowsnest/) with µStreamer |
| Timelapse videos | [moonraker-timelapse](https://github.com/mainsail-crew/moonraker-timelapse) |
| Vibration measurement (input shaping) | Klipper with the accelerometer that Creality sells for the pad. [How to measure](docs/configuration.md#input-shaping-print-faster-without-ripples) |
| Phone app | [Mobileraker](https://mobileraker.com/) works as it is. Its notifications are off until you set them up |
| Home Assistant | Works with the Moonraker integration. [How to connect](docs/home-assistant.md) |
| Print failure detection | [Obico](https://www.obico.io/), off until you set it up |

You [choose the web page and the touchscreen program](docs/configuration.md#choose-the-web-page-and-the-touchscreen) in a small settings file. The other ones stay off and use no memory.

The exact versions are in [`image/versions.env`](image/versions.env). The whole system takes about 300 MB of storage. With everything running it uses about 200 MB of the 2 GB of memory.

## How it differs from other Debian images for the Sonic Pad

This is a fork of [Teichoui/SonicPad-Debian](https://github.com/Teichoui/SonicPad-Debian), which continues the work of [Jpe230](https://github.com/Jpe230/SonicPad-Debian). Those images are ordinary Debian systems that you can change freely. They must be shut down properly, because cutting the power can damage them.

This edition makes a different trade:

- **The system is read-only.** Changes you make to it are gone after a restart. Your printer settings, print files, Wi-Fi networks and password are kept.
- **There is room for two systems.** An update goes into the spare half. If it does not work, the pad returns to the old one.
- **Updates come as one complete system.** You do not update Klipper or the web page separately, and there are no compilers on the pad.
- **You can still add plugins** for Klipper and Moonraker. They live [in a folder of their own](docs/configuration.md#plugins).

If you want to install extra programs on the pad itself, one of the other two projects suits you better.

## Before you start

You need:

- a Creality Sonic Pad
- a computer with a USB-A port (Windows is the easiest)
- a USB-A to USB-A **data** cable
- a paper clip

Two things to know first:

1. **Flashing replaces the system on the pad.** Copy off anything you want to keep, such as `printer.cfg` and your print files.
2. **Your printer's own board may need new firmware too.** Klipper on the pad and Klipper on the printer must be about the same version. Until that is done you cannot print. See [The printer's board](docs/printer-board.md).

## Guides

1. [Install it on the pad](docs/install.md)
2. [Set it up](docs/configuration.md): Wi-Fi, password, printer, camera, programs, plugins
3. [The printer's board](docs/printer-board.md)
4. [Connect Home Assistant](docs/home-assistant.md)
5. [Update it, or go back](docs/updating.md)
6. [When something goes wrong](docs/troubleshooting.md)

For the curious and for contributors:

- [How it works](docs/how-it-works.md)
- [How it is tested, and what is not tested](docs/testing.md)
- [Build it yourself](docs/building.md)

## Known limits

- The pad needs Creality's old kernel (Linux 4.9), so it cannot move to a newer Debian. Debian 12 gets security updates until about the middle of 2028.
- Do not make the pad reachable from the internet. Anyone who can open the web page can control the printer.
- A file that is being saved at the moment the power goes can still be lost. A print stops when the power goes and cannot be continued.
- WPA3-only Wi-Fi networks do not work. Use WPA2, or WPA2/WPA3 mixed.

## Credits and licence

- [Jpe230](https://github.com/Jpe230) brought Debian to the Sonic Pad, and [Teichoui](https://github.com/Teichoui) maintains and improved it. The kernel, drivers and flashing tools here come from their work.
- The people behind Klipper, Moonraker, Fluidd, Mainsail, HelixScreen, KlipperScreen, Crowsnest, moonraker-timelapse, Mobileraker and Obico.

GPL-3.0, see [LICENSE](LICENSE). This project is not connected to Creality. You use it at your own risk.
