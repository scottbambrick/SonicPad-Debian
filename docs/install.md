# Install it on the pad

Allow about 45 minutes. Flashing itself takes about 10.

## 1. Save what you want to keep

Flashing replaces the system and its settings. From Creality's web page, download `printer.cfg` and the other settings files. Copy your print files too.

Files in the pad's large storage area may survive the flash, but do not count on it.

## 2. Download

From the [releases page](../../../releases):

- `sonicpad-debian-VERSION.img.zip`
- `SHA256SUMS`

Unzip the image. To check the download, compare the result of this command with the line in `SHA256SUMS`:

- Windows: `certutil -hashfile sonicpad-debian-VERSION.img SHA256`
- macOS: `shasum -a 256 sonicpad-debian-VERSION.img`
- Linux: `sha256sum sonicpad-debian-VERSION.img`

You also need the flashing program, from the [`tools`](tools/) folder. The steps below are for Windows. For macOS and Linux, use Creality's own instructions in [`officialInstructions`](officialInstructions/).

## 3. Flash with Windows

1. Unzip `PhoenixSuit_Windows_V1.10.zip`. Right-click `PhoenixSuit.exe` and choose **Run as administrator**.
2. Choose **Firmware**, then **Image**, and pick the `.img` file. Leave the program open.
3. Turn the pad **off**. Plug the USB cable into the pad's bottom port, marked **CAM**, and into the computer. Other ports do not work.
4. Hold down the **outermost** recessed button with the paper clip and turn the pad **on**. The screen stays black and the light on the side comes on. Let go of the button.
5. The first time, Windows needs a driver:
   1. Open **Device Manager** and find **Unknown Device** under **Other devices**.
   2. Right-click it, choose **Update driver**, then **Browse my computer for drivers**.
   3. Pick the `Drivers` folder inside the PhoenixSuit folder.
6. PhoenixSuit asks whether to start. Click **Yes**. If it asks to format, click **Yes** as well.
7. Wait at least 10 minutes. **Do not unplug or switch off anything**, even if the program says "No Device" for a while.
8. When it says it is finished, unplug the cable. The pad starts by itself.

### If Windows does not see the pad

Try another cable first. Many USB-A to USB-A cables only carry power.

If Device Manager shows **Code 52**, Windows is refusing the old driver:

1. Open **Settings > System > Recovery**. Under **Advanced startup**, choose **Restart now**.
2. Choose **Troubleshoot > Advanced options > Startup Settings > Restart**.
3. Press **7** (Disable driver signature enforcement).
4. Install the driver again as in step 5 above. The setting goes back to normal at the next restart.

On Windows 11, **Memory integrity** can also block the driver. It is under **Windows Security > Device security > Core isolation**. Turn it back on when you are done.

## 4. First start

The first start takes longer than later ones, because the pad prepares its storage and makes its own passwords and keys. HelixScreen then appears and asks for your Wi-Fi network and printer.

Next: [Set it up](configuration.md). Start with changing the password.

## Going back to Creality's firmware

Flash Creality's own image the same way. You find it on [Creality's GitHub page](https://github.com/CrealityOfficial/Creality_Sonic_Pad_Firmware). If you changed the firmware of your printer's board, that has to go back as well.
