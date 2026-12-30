# Set it up

## Change the password

Everyone who reads this page knows the first password, so change it now. From a computer on the same network:

```
ssh sonic@sonicpad.local
```

If that name does not work, use the pad's IP address. HelixScreen shows it under the network settings. The first password is `pad`. Then type:

```
passwd
```

The new password is kept after a restart and after an update. You cannot log in as `root`; put `sudo` in front of a command that needs it.

If you use an SSH key, put it in `~/.ssh/authorized_keys`. That is kept too.

## Wi-Fi and time zone

Both are easiest on the touchscreen. Over SSH:

```
sudo nmcli device wifi connect "NETWORK NAME" password "PASSWORD"
sudo timedatectl set-timezone Europe/Amsterdam
```

Every pad makes up its own Wi-Fi hardware address on its first start. To use the address the pad had before, for instance because your router gives it a fixed IP address, write it to this file and restart:

```
echo AA:BB:CC:DD:EE:FF | sudo tee /etc/wifi/xr_wifi.conf
```

The pad can also use a network cable.

## Your printer

Open the pad's address in a browser. In Fluidd, go to **Configuration** and open `printer.cfg`. The file only has an example in it.

1. Find a starting point for your printer in [Klipper's examples](https://github.com/Klipper3d/klipper/tree/master/config), or use the `printer.cfg` you saved.
2. Keep the line `[include fluidd.cfg]` at the top. Fluidd needs it.
3. Set `serial:` to your printer. To see its name, turn the printer on, connect it and type `ls /dev/serial/by-id/` over SSH.

Settings from Creality's firmware mostly work, but not all. These are the usual differences:

| In Creality's file | In standard Klipper |
|---|---|
| `max_accel_to_decel` | `minimum_cruise_ratio` |
| `serial: /dev/serial/by-id/...` | often a different name, so check it |
| extra sections made by Creality | leave them out |

Then read [The printer's board](printer-board.md).

## Input shaping: print faster without ripples

A moving printer shakes a little, and at higher speeds you see that as ripples in the print. Klipper can cancel most of it once it knows how your printer shakes. The accelerometer that Creality sells for the pad measures that. Everything it needs is already on the pad.

**Prepare**

1. Turn the pad off and plug the sensor into its own port on the pad. Turn the pad on.
2. In `printer.cfg`, add this line below `[include fluidd.cfg]`:

   ```
   [include accelerometer.cfg]
   ```

   If your file already has the sections `[mcu rpi]`, `[adxl345]` and `[resonance_tester]` from Creality's firmware, use those instead. They work as they are.
3. In `accelerometer.cfg`, set `probe_points` to the middle of your bed. Save and restart Klipper.
4. In Fluidd's console, type `ACCELEROMETER_QUERY`. You should see three numbers. If you see `Invalid adxl345 id`, the sensor is not connected properly.

**Measure**

1. Fix the sensor firmly to the **print head**. It must not wobble.
2. Home the printer (`G28`).
3. Start the measurement for the X axis. Use the input shaper page on the touchscreen, which also shows a graph, or type `SHAPER_CALIBRATE AXIS=X` in Fluidd's console. The printer hums and shakes for a few minutes. That is normal. Stay with it, and press the emergency stop if something hits or comes loose.
4. On a printer with a bed that moves back and forth, fix the sensor to the **bed**. On other printers, leave it on the print head. Then do the same for the Y axis: `SHAPER_CALIBRATE AXIS=Y`.
5. Type `SAVE_CONFIG`. Klipper writes the result at the bottom of `printer.cfg` and restarts.

**Afterwards**

Remove the line `[include accelerometer.cfg]` again. The results stay. Without that line, a print can never stop because of the sensor.

Klipper also reports a `max_accel` for each axis. Going above it makes corners softer. [Klipper's guide](https://www.klipper3d.org/Measuring_Resonances.html) explains the results.

Measure again after a change that affects how the printer moves, such as a new print head, tighter belts or a different place to stand.

## Camera

Plug a USB camera into any port and restart the pad. The settings are in `crowsnest.conf`, next to `printer.cfg`. If you see no picture, lower the resolution to `640x480` first.

Add the camera in Fluidd under **Settings > Cameras**, with these addresses:

- stream: `/webcam/?action=stream`
- snapshot: `/webcam/?action=snapshot`

## Printing from a USB stick

1. Copy the G-code files from your slicer to the stick. FAT32, exFAT and NTFS all work.
2. Plug it into the pad. The touchscreen says that a USB drive is connected.
3. On the touchscreen, open the list of print files, choose the USB drive and pick a file.

HelixScreen copies the file to the pad and prints the copy, so you can take the stick out once the print has started. The copies stay in the folder `usb_prints`; delete them in Fluidd when you need the space. Fluidd does not show the stick itself.

The pad can read the stick but cannot write to it, so you can pull it out at any time. Over SSH you find the files in `/media`.

## Timelapse videos

Add this line to `printer.cfg`:

```
[include timelapse.cfg]
```

Your slicer must call `TIMELAPSE_TAKE_FRAME` at every layer change. The project's [guide](https://github.com/mainsail-crew/moonraker-timelapse/blob/main/docs/configuration.md) shows how. Videos appear in Fluidd.

## Obico

Obico does nothing until it has a settings file. To connect the pad to your account or your own server:

```
cp ~/moonraker-obico/moonraker-obico.cfg.sample ~/printer_data/config/moonraker-obico.cfg
nano ~/printer_data/config/moonraker-obico.cfg
```

Set `url` to your server and `path` under `[logging]` to `/home/sonic/printer_data/logs/moonraker-obico.log`. Then:

```
cd ~/moonraker-obico
~/moonraker-obico-env/bin/python -m moonraker_obico.link -c ~/printer_data/config/moonraker-obico.cfg
sudo systemctl restart moonraker-obico
```

## What is kept, and what is not

| Kept after a restart and an update | Gone after a restart |
|---|---|
| Everything in `~/printer_data`: settings, print files, history, videos, logs | Programs you install with `apt` |
| Touchscreen settings | Changes to system files |
| Wi-Fi networks and Wi-Fi address | Other files in your home folder |
| Password and SSH keys | The system log |
| Name of the pad and time zone | |
