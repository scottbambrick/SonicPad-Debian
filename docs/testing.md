# How it is tested

GitHub builds the image and runs these tests after every change. See the [Actions page](../../../actions) for the results.

The tests run the finished system in an emulated computer with the same type of processor and the same amount of memory. Its storage is laid out from the real flashing tables, and a stand-in for the boot loader picks the slot from the real boot settings. The kernel is the same version with the same options as the pad's kernel, plus drivers for the emulated parts. Its screen is a piece of memory that programs draw in the same way as on the pad.

| Test | What it does |
|---|---|
| `start` | Starts a freshly flashed pad. Checks that all programs run, Klipper works with the helper for the accelerometer and calculates the right input shaper from made-up vibrations, USB sticks can be read and pulled out, a plugin works, Mainsail and KlipperScreen can be chosen, Mobileraker connects, a file can be uploaded, a timelapse video can be made and the touchscreen shows a picture. Changes settings, restarts, and checks what was kept and what was not. |
| `update` | Refuses a broken download. Installs an update, then lets it fail in two ways: a power cut before it is confirmed, and a program that does not run. Checks that the pad returns to the old system. Finally lets it succeed. |
| `powercut` | Cuts the power 14 times, while starting and while busy, then checks the files. |
| `replay` | Records every write to the storage during an update and heavy use. Then works out what the storage would look like if the power had gone at hundreds of points in between, including writes that had not fully arrived yet. At every point there must be a complete system to start, and the storage must repair itself. |

In the first version that passed, the `replay` test checked 242 moments and the `update` and `powercut` tests found the settings and files whole every time.

## What the tests cannot show

These parts only exist in a real pad:

- the screen, touch and brightness
- Wi-Fi
- the USB ports, camera and printer connection
- USB sticks with exFAT (FAT32 and NTFS are tested)
- the accelerometer itself
- Creality's own kernel and boot loader
- flashing over USB
- speed and temperature

If you try the image on a pad, reports about these are very welcome.

## Run a test yourself

On Ubuntu 24.04, with the files from a finished build in the folder `out`:

```
sudo apt install qemu-system-arm ipxe-qemu sshpass gcc-9-aarch64-linux-gnu flex bison bc libssl-dev
tests/build-kernel.sh out/kernel
python3 tests/pad.py start out
```
