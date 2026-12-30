# Connect Home Assistant

[Home Assistant](https://www.home-assistant.io/) reads everything from the pad over the network. Nothing extra has to run on the pad.

## See and control the printer

1. In Home Assistant, install the [Moonraker integration](https://github.com/marcolivierarsenault/moonraker-home-assistant) through HACS and restart Home Assistant.
2. Go to **Settings > Devices & services > Add integration** and choose **Moonraker**.
3. Fill in the pad's IP address and port `7125`. Home Assistant does not find the pad by itself. Give the pad a fixed address in your router, so it stays the same.

You get the progress and remaining time of a print, all temperatures, the camera, and buttons to pause, resume and stop.

Two things add a little more:

- `[include temperatures.cfg]` in `printer.cfg` adds the temperature of the pad.
- If your home network does not use a private address (starting with `192.168.`, `10.` or `172.16.` to `172.31.`), add Home Assistant's address to `trusted_clients` in `moonraker.conf`.

## Switch the printer with a smart plug

If the printer is on a smart plug that Home Assistant controls, Fluidd and Mainsail can have an on/off button for it. The button does not work during a print.

> **Is the pad powered from the same plug?** Then do not use this. Switching the printer off would cut the pad's power as well. The pad survives that, but it cannot switch the plug on again.

1. In Home Assistant, open your profile, go to **Security** and make a **long-lived access token**. A token can do everything its user can, so use a separate user that is not an administrator.
2. On the pad, over SSH, put the token in a file that the web page cannot show:

   ```
   nano ~/printer_data/moonraker.secrets
   ```

   ```
   [home_assistant]
   token: PASTE-THE-TOKEN-HERE
   ```

3. In the web page, open `homeassistant.conf`. Fill in the address of Home Assistant and the entity ID of the plug.
4. Add this line to `moonraker.conf` and save it with a restart:

   ```
   [include homeassistant.conf]
   ```

A hot print head needs its fan to cool down. Let it get below 50 °C before you switch the printer off.

## Use MQTT instead

If you prefer MQTT, Moonraker can send its values to a broker. Add this to `moonraker.conf`, with your own values:

```
[mqtt]
address: 192.168.0.2
username: {secrets.mqtt.username}
password: {secrets.mqtt.password}
enable_moonraker_api: False
status_objects:
    print_stats
    display_status
    extruder=temperature,target
    heater_bed=temperature,target
```

Put the name and password in `~/printer_data/moonraker.secrets`:

```
[mqtt]
username: NAME
password: PASSWORD
```

You then have to make the sensors in Home Assistant yourself. [Moonraker's guide](https://moonraker.readthedocs.io/en/latest/configuration/#mqtt) lists all options.
