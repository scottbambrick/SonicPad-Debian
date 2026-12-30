# Update it, or go back

The pad has room for two systems, called slot A and slot B. One is running. An update goes into the other one, so the running system is never touched.

## Install an update

1. On the [releases page](../../../releases), copy the link to `sonicpad-debian-update-VERSION.tar`.
2. Make sure nothing is printing.
3. Log in over SSH and type:

   ```
   sudo sonicpad-update LINK
   ```

The pad checks the file, writes it, reads it back to be sure, and restarts into the new system. You need no cable.

You can also copy the file to the pad and give its name instead of a link.

## What happens after the restart

The new system is on trial at first. The pad checks for a minute that Klipper, Moonraker, the web page and the touchscreen run, and that the network is back if it was there before.

- **If all is well**, the new system becomes the normal one.
- **If something does not work** within 10 minutes, the pad restarts into the old system.
- **If the pad hangs**, switch it off and on. It then starts the old system.

There is one gap: if the new system is so broken that it cannot even begin to start, the pad cannot switch back by itself. Then you flash it over USB again. The tests for every release include starting the new system, to make this unlikely.

Do not switch the pad off while it is installing. If the power does go, the old system still starts.

## See what is installed

```
sudo sonicpad-update --status
```

## Go back to the previous system

```
sudo sonicpad-update --switch
```

Your settings and files are shared by both systems, so you keep them either way.

## When the printer's board needs new firmware too

If an update brings a newer Klipper, the release notes say whether the printer's board must be updated as well. See [The printer's board](printer-board.md).
