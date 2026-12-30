# The printer's board

Klipper has two halves: one on the pad and one on the printer's own board. They must match. If your printer still has the Klipper that Creality supplied, the pad will report that the two versions do not fit, and you cannot print until you update the board.

> **Do this last.** First make sure that the pad works: Wi-Fi, touchscreen, camera and a few restarts. Going back is easy while the printer still has its old firmware.

## Ready-made firmware

Each release has firmware for the boards below, made from exactly the same Klipper version as the pad.

| File | For |
|---|---|
| `creality-ender3-s1-pro-stm32f401-VERSION.bin` | Ender-3 S1 Pro with an **STM32F401** chip |

Creality used different chips in the same model. The wrong file will not work, so read the text on the large square chip on the board before you continue. Boards marked `STM32F103` need different firmware.

The settings used are in [`image/printer-firmware`](../image/printer-firmware). For the board above:

| Setting | Value |
|---|---|
| Chip | STM32F401 |
| Bootloader offset | 64 KiB |
| Clock | 8 MHz crystal |
| Connection | serial, USART2 on PA3/PA2 |
| Speed | 250000 |

Klipper's own example file for this printer mentions other pins. The values here were read from the firmware Creality supplied.

## Other boards

Add a file with your board's settings to `image/printer-firmware`, and the next build makes the firmware for you. See [Build it yourself](building.md). The top of [Klipper's example file](https://github.com/Klipper3d/klipper/tree/master/config) for your printer lists the right choices.

## Put it on the printer (Ender-3 S1 Pro)

You need an SD card of 32 GB or less, formatted as FAT32.

1. Copy the `.bin` file to the card. Use a file name that this printer has **not seen before**, such as `klipper1.bin`. The printer ignores a name it has already used.
2. For the STM32F401 board, put the file in a folder named `STM32F4_UPDATE`.
3. Turn the printer off, insert the card and turn it on.
4. Wait 30 seconds. The printer's own screen stays blank or frozen from now on; that is normal with Klipper.
5. Turn the printer off, take out the card and turn it on again.

In Fluidd, choose **Firmware restart**. If the pad connects, it worked.

## Before the first print

Check these again, even if your old values were good. Stay near the printer and be ready to press **Emergency stop**.

1. Each axis homes in the right direction and stops at its switch.
2. The hotend and bed heat up, and their temperatures look right.
3. Run `PID_CALIBRATE` for both.
4. Set the nozzle height (Z offset) and make a new bed mesh.
5. Print something small.
