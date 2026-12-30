# The printer's board

Klipper has two halves: one on the pad and one on the printer's own board. They should be the same version. With the old Klipper that Creality put on an Ender-3 S1 Pro, the pad does connect, but it warns that the board's software is out of date and should be replaced. Other boards may not connect at all until you update them. We have not printed with the old version, so update the board first.

> **Do this last.** First make sure that the pad works: Wi-Fi, touchscreen, camera and a few restarts. Going back is easy while the printer still has its old firmware.

## Ready-made firmware

Each release has firmware for the boards below, made from exactly the same Klipper version as the pad.

| File | For |
|---|---|
| `creality-ender3-s1-pro-stm32f401-VERSION.bin` | Ender-3 S1 Pro with an **STM32F401** chip |
| `creality-stm32f401-usart1-VERSION.bin` | Ender-5 S1, Sermoon V1, Ender-3 S1 and S1 Plus, with an **STM32F401** chip |
| `creality-stm32f103-28k-VERSION.bin` | Printers with an **STM32F103** chip: Ender-3 V2, V2 Neo, Pro (board 4.2.2 or 4.2.7), Max, S1 and S1 Plus, Ender-2 Pro, Ender-5 Pro, Ender-6, CR-6 SE, CR-30, Sermoon D1 |
| `creality-cr10-smart-pro-stm32f103-VERSION.bin` | CR-10 Smart Pro |

**Only the first file has been tried on a real printer.** On an Ender-3 S1 Pro the board installed it, the pad connected, and moving and heating work. The others have not been tried; they use the values in Klipper's example files. If the pad cannot connect to an Ender-3 S1 or S1 Plus with an STM32F401 chip, try the first file: the S1 Pro turned out to use another connection than Klipper's example says.

Creality used different chips in the same model. The wrong file will not work, so read the text on the large square chip on the board before you continue. Older printers with an 8-bit chip (`ATMEGA1284P` or `ATMEGA2560`) are not in this list. Their firmware has to be sent from a computer, as Klipper's own guide explains.

The settings used are in [`image/printer-firmware`](../image/printer-firmware). For the Ender-3 S1 Pro:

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
2. For the STM32F401 board, put the file in a folder named `STM32F4_UPDATE`. It must be the **only** `.bin` file in that folder. With an older file next to it, our printer skipped the new one.
3. Turn the printer off, insert the card and turn it on.
4. Wait a full minute, and do not switch anything off in that time. The printer's own screen stays blank or frozen from now on; that is normal with Klipper.
5. Turn the printer off, take out the card and turn it on again.

In Fluidd, choose **Firmware restart**. If the pad connects, look at the version of `mcu` on Fluidd's **System** page. It should be the same as the version of Klipper. If it still shows the old one, the board skipped the file: check the folder and use another file name.

> **Are the pad and the printer on the same switch?** Shut the pad down first. Then leave the power off for a full minute. After 14 seconds our pad did not start again; after a minute it did.

## Before the first print

Check these again, even if your old values were good. Stay near the printer and be ready to press **Emergency stop**.

1. Each axis homes in the right direction and stops at its switch.
2. The hotend and bed heat up, and their temperatures look right.
3. Run `PID_CALIBRATE` for both.
4. Set the nozzle height (Z offset) and make a new bed mesh.
5. Print something small.
