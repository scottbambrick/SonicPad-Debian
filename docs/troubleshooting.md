# When something goes wrong

## The screen stays black after flashing

Wait five minutes; the first start is slow. Then switch the pad off and on. If the screen is still black, look for a device named `sonicpad` in your router's list, or connect a network cable.

- **The pad is on the network:** only the touchscreen program has a problem. Open the pad's address in a browser, and see the next section.
- **The pad is not on the network:** flash it again. If that does not help, flash Creality's firmware to see if the pad itself is fine.

## The touchscreen does not respond, or its brightness does not change

Log in over SSH and restart the touchscreen program:

```
sudo systemctl restart helixscreen
sudo journalctl -u helixscreen -b --no-pager | tail -n 50
```

If the brightness slider does nothing, create the file `~/printer_data/config/helixscreen/sonicpad.env` with this line, and restart the program:

```
HELIX_BACKLIGHT_DEVICE=brightness
```

You can also [switch to KlipperScreen](configuration.md#choose-the-web-page-and-the-touchscreen) to see if the problem is in HelixScreen or in the pad.

The pad keeps printing if the touchscreen program stops. Use the web page meanwhile.

## Klipper reports an error

| Message | What to do |
|---|---|
| `mcu 'rpi': Unable to connect` | The accelerometer's helper is not running. Type `sudo systemctl restart klipper_mcu`, then restart Klipper |
| `Invalid adxl345 id` | The accelerometer is not plugged in properly |
| `mcu 'mcu': Unable to connect` | The printer is off, unplugged, or `serial:` in `printer.cfg` is wrong |
| `Section '...' is not a valid config section` | Klipper does not have that part. If it is a plugin, see [Plugins](configuration.md#plugins) |
| `MCU Protocol error` or `Command format mismatch` | The printer's board has a different Klipper version. See [The printer's board](printer-board.md) |
| `Option '...' is not valid in section '...'` | That line comes from Creality's version. Remove it, or look up its replacement in [Klipper's list of changes](https://www.klipper3d.org/Config_Changes.html) |

## Settings are gone after every restart

The pad could not use its storage and is working from memory. To see why:

```
sudo dmesg | grep sonicpad:
```

If it says that the files area is damaged, the pad has left it alone so that you can still rescue files from it. To start clean, flash the pad again.

## Wi-Fi does not connect

- The pad only sees 2.4 GHz networks.
- WPA3-only networks do not work.
- If your router gives the pad a fixed address, note that the pad has a new hardware address. See [Set it up](configuration.md#wi-fi-and-time-zone).

## An update failed

`sudo sonicpad-update --status` shows when. The old system keeps working. Try again, and if it fails twice, open an issue.

## Reporting a problem

Please include the output of these commands:

```
sudo sonicpad-update --status
systemctl --failed
sudo dmesg | grep sonicpad:
```

Klipper's log is `~/printer_data/logs/klippy.log`. **Read it before you share it.** Logs and settings files can contain the names of your print files, your network address and the key to your Obico account.
