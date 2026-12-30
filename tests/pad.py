#!/usr/bin/env python3
"""Run the finished system in an emulated Sonic Pad and try to break it.

  pad.py TEST FOLDER

FOLDER holds the output of make-image.sh plus the test kernel ("kernel").
Tests:
  start      first start after flashing, settings, restart, touchscreen
  update     install an update, confirm it, and survive a failed one
  powercut   cut the power at random moments, again and again
  replay     record every write during an update and heavy use, then check the
             storage for a power cut at hundreds of points in between

The emulated pad starts the way the real one does: the storage is laid out
from the flashing tables, and the boot loader's settings pick the slot. Not
covered: the real screen, touch, Wi-Fi, camera and Creality's kernel.
"""
import base64
import json
import os
import pathlib
import random
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
import zlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "image" / "tools"))
import bootenv  # noqa: E402

SECTOR = 512
DISK_SECTORS = 15273600         # the storage of a real pad
RESERVED = 40960
PASSWORD = "pad"


def say(text):
    print(f"[{time.strftime('%T')}] {text}", flush=True)


def need(condition, text):
    if not condition:
        raise SystemExit(f"FAILED: {text}")
    say(f"ok: {text}")


class Pad:
    """One emulated pad: its storage, boot loader and power switch."""

    def __init__(self, folder, name):
        self.folder = pathlib.Path(folder).resolve()
        self.work = pathlib.Path(tempfile.mkdtemp(prefix=f"{name}-", dir=self.folder))
        self.disk = self.work / "disk.img"
        self.console = self.work / "console.txt"
        self.vm = None
        self.log = None
        self.parts = {}
        base = {"start": 0, "update": 10, "powercut": 20, "replay": 30}[name]
        self.ssh_port, self.web_port, self.api_port = 2200 + base, 8000 + base, 7100 + base

    # --- storage -----------------------------------------------------------
    def flash(self):
        """Lay out the storage the way the pad's boot loader does it."""
        table = (self.folder / "sunxi_mbr.fex").read_bytes()[:16384]
        assert zlib.crc32(table[4:]) == struct.unpack_from("<I", table)[0]
        count = struct.unpack_from("<I", table, 24)[0]
        with open(self.disk, "wb") as d:
            d.truncate(DISK_SECTORS * SECTOR)
            entries = b""
            for i in range(count):
                e = table[32 + 128 * i:160 + 128 * i]
                _, at, _, size = struct.unpack_from("<4I", e)
                name = e[32:48].rstrip(b"\0").decode()
                at += RESERVED
                size = size or DISK_SECTORS - 33 - at
                self.parts[name] = (i + 1, at, size)
                entries += struct.pack(
                    "<16s16sQQQ72s",
                    uuid.UUID("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7").bytes_le,
                    uuid.uuid4().bytes, at, at + size - 1, 0x8000 << 48,
                    name.encode("utf-16le"))
            entries = entries.ljust(128 * 128, b"\0")

            def header(mine, other, where):
                h = struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92, 0, 0,
                                mine, other, 34, DISK_SECTORS - 34, bytes(16), where,
                                128, 128, zlib.crc32(entries))
                return h[:16] + struct.pack("<I", zlib.crc32(h)) + h[20:]
            last = DISK_SECTORS - 1
            d.seek(446)
            d.write(bytes.fromhex("00000200eeffffff01000000ffffffff"))
            d.seek(510)
            d.write(b"\x55\xaa" + header(1, last, 2))
            d.seek(2 * SECTOR)
            d.write(entries)
            d.seek((last - 32) * SECTOR)
            d.write(entries + header(last, 1, last - 32))
            # Old rubbish where the files go, as on a pad that ran something else
            for name in ("UDISK", "rootfs_data"):
                d.seek(self.parts[name][1] * SECTOR)
                d.write(os.urandom(4 << 20))
        files = {"boot-resource": "boot-resource.fex", "boot-resource1": "boot-resource1.fex",
                 "env": "env.fex", "env-redund": "env.fex", "bootA": "boot.img",
                 "rootfsA": "rootfs.squashfs", "rootfs_data": "settings.fex"}
        for part, file in files.items():
            self.write(part, self.folder / file)

    def write(self, part, file):
        _, at, size = self.parts[part]
        assert file.stat().st_size <= size * SECTOR, f"{file} is too big for {part}"
        subprocess.run(["dd", f"if={file}", f"of={self.disk}", "bs=1M", "conv=notrunc,sparse",
                        "oflag=seek_bytes", f"seek={at * SECTOR}", "status=none"], check=True)

    def read(self, part, size=None):
        _, at, sectors = self.parts[part]
        with open(self.disk, "rb") as d:
            d.seek(at * SECTOR)
            return d.read(size or sectors * SECTOR)

    def slot(self):
        """What the boot loader does: newest settings, then look up the names."""
        env = bootenv.newest(self.read("env"), self.read("env-redund"))
        assert env, "both copies of the boot settings are damaged"
        return env["boot_partition"][-1], env["root_partition"][-1]

    # --- power -------------------------------------------------------------
    def on(self, record=False):
        boot, root = self.slot()
        assert self.read(f"boot{boot}", 8) == b"ANDROID!", f"no kernel in slot {boot}"
        args = ["qemu-system-aarch64", "-M", "virt,gic-version=3", "-cpu", "cortex-a53",
                "-smp", "4", "-m", "2048", "-kernel", str(self.folder / "kernel"),
                "-append", "console=ttyAMA0,115200 rootwait init=/sbin/init rdinit=/rdinit "
                "video=vfb:1024x600M-32@60 vfb.videomemorysize=4915200 "
                f"loglevel=6 cma=32M gpt=1 systemd.show_status=1 root=/dev/vda{self.parts['rootfs' + root][0]}",
                "-display", "none", "-serial", f"file:{self.console}", "-no-reboot",
                "-qmp", f"unix:{self.work}/qmp,server=on,wait=off",
                "-device", "virtio-tablet-pci", "-device", "usb-ehci,id=usb",
                "-netdev", f"user,id=n,hostfwd=tcp:127.0.0.1:{self.ssh_port}-:22,"
                f"hostfwd=tcp:127.0.0.1:{self.web_port}-:80,"
                f"hostfwd=tcp:127.0.0.1:{self.api_port}-:7125",
                "-device", "virtio-net-pci,netdev=n",
                "-blockdev", f"driver=file,filename={self.disk},node-name=f0",
                "-blockdev", "driver=raw,file=f0,node-name=r0"]
        node = "r0"
        if record:
            self.log = self.work / "writes.log"
            self.log.write_bytes(b"")
            args += ["-blockdev", f"driver=file,filename={self.log},node-name=f1",
                     "-blockdev", "driver=blklogwrites,file=r0,log=f1,node-name=w0"]
            node = "w0"
        args += ["-device", f"virtio-blk-pci,drive={node}"]
        self.vm = subprocess.Popen(args)

    def hardware(self, command, **arguments):
        """Plug something in or pull it out."""
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(f"{self.work}/qmp")
            stream = s.makefile("rw")
            stream.readline()
            for message in ({"execute": "qmp_capabilities"},
                            {"execute": command, "arguments": arguments}):
                stream.write(json.dumps(message) + "\n")
                stream.flush()
                while "return" not in (answer := json.loads(stream.readline())):
                    assert "error" not in answer, answer

    def cut(self):
        """Pull the plug."""
        self.vm.kill()
        self.vm.wait()

    def wait_off(self, seconds=180):
        """Wait until the system has restarted or powered off by itself."""
        self.vm.wait(timeout=seconds)

    # --- talking to it -----------------------------------------------------
    def ssh(self, command, check=True, password=PASSWORD, timeout=600):
        r = subprocess.run(
            ["sshpass", "-p", password, "ssh", "-q", "-p", str(self.ssh_port),
             "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=10", "sonic@127.0.0.1", command],
            capture_output=True, text=True, timeout=timeout)
        if check and r.returncode:
            raise SystemExit(f"FAILED: {command}\n{r.stdout}{r.stderr}")
        return r.stdout.strip()

    def sudo(self, command, check=True, password=PASSWORD):
        quoted = command.replace("'", "'\\''")
        return self.ssh(f"echo {password} | sudo -S -p '' sh -c '{quoted}'", check, password)

    def api(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.api_port}{path}", timeout=10) as r:
            return json.load(r)["result"]

    def until(self, what, test, seconds=420):
        end = time.time() + seconds
        while time.time() < end:
            if self.vm.poll() is not None:
                self.explain()
                raise SystemExit(f"FAILED: the pad stopped while waiting for {what}")
            try:
                result = test()
                if result:
                    return result
            except (OSError, ValueError, KeyError, SystemExit, subprocess.TimeoutExpired):
                pass
            time.sleep(3)
        self.explain()
        raise SystemExit(f"FAILED: {what} did not happen within {seconds} s")

    def ready(self, password=PASSWORD):
        began = time.time()
        self.until("SSH", lambda: self.ssh("echo yes", password=password) == "yes")
        self.until("Moonraker", lambda: self.api("/server/info"))
        say(f"ready after {time.time() - began:.0f} s (emulated, a real pad is faster)")

    def explain(self):
        print(f"--- last lines of the console ({self.console}) ---")
        print("\n".join(self.console.read_text(errors="replace").splitlines()[-60:]))

    def screenshot(self, target):
        """Save what is in the pad's screen memory, /dev/fb0, as a picture."""
        width, height = 1024, 600
        raw = base64.b64decode(self.ssh(f"head -c {width * height * 4} /dev/fb0 | base64 -w0"))
        rows = bytearray()
        for y in range(height):
            line = raw[y * width * 4:(y + 1) * width * 4]
            rgb = bytearray(width * 3)
            rgb[0::3], rgb[1::3], rgb[2::3] = line[0::4], line[1::4], line[2::4]
            rows += b"\0" + rgb

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        target.write_bytes(b"\x89PNG\r\n\x1a\n"
                           + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))

    def partition_file(self, part):
        """A copy of one partition, for checks."""
        _, at, size = self.parts[part]
        target = self.work / f"{part}.part"
        subprocess.run(["dd", f"if={self.disk}", f"of={target}", "bs=1M", "conv=sparse",
                        "iflag=skip_bytes,count_bytes", f"skip={at * SECTOR}",
                        f"count={size * SECTOR}", "status=none"], check=True)
        os.truncate(target, size * SECTOR)
        return target


def fsck(file, *options):
    return subprocess.run(["e2fsck", *options, str(file)], capture_output=True, text=True)


SERVICES = "klipper klipper_mcu moonraker crowsnest helixscreen nginx ssh NetworkManager systemd-timesyncd avahi-daemon"


def check_services(pad):
    for name in SERVICES.split():
        pad.until(name, lambda n=name: pad.ssh(f"systemctl is-active {n}", check=False) == "active", 120)
    say(f"ok: running: {SERVICES}")
    # A program that stops right after starting also looks active for a moment.
    pad.until("the camera program gets past its start",
              lambda: "Prepare Startup" in pad.ssh("cat ~/printer_data/logs/crowsnest.log", check=False), 60)
    say("ok: the camera program starts")


# Klipper's own calculation, on made-up vibrations of a printer that shakes at 50 Hz
SHAPER = """cd ~/klipper/klippy && ~/klippy-env/bin/python - <<'END'
import sys
import numpy as np
sys.path.insert(0, ".")
from extras import shaper_calibrate
t = np.arange(0, 15, 1 / 3200)
noise = np.random.default_rng(1).normal(0, 200, (3, len(t)))
shake = 5000 * np.sin(2 * np.pi * 50 * t) * (1 + np.sin(2 * np.pi * 0.7 * t))
helper = shaper_calibrate.ShaperCalibrate(None)
data = helper.process_accelerometer_data("x", np.stack([t, noise[0] + shake, noise[1], noise[2]], 1))
data.normalize_to_frequencies()
best, _ = helper.find_best_shaper(data, scv=5., logger=print)
print(best.name, round(best.freq, 1))
END"""


def check_accelerometer(pad):
    """Everything except the sensor itself, which the emulated pad does not have."""
    folder = "~/printer_data/config"

    def klipper(settings):
        pad.ssh(f"printf '%s\\n' '{settings}' > {folder}/printer.cfg")
        # A second helper plays the part of the printer's board. It gets a fresh
        # start every time, because an earlier error makes it refuse new settings.
        pad.sudo("systemctl stop klipper; systemctl stop test-printer 2> /dev/null; "
                 "systemd-run -q --unit=test-printer /usr/bin/klipper_mcu -I /tmp/test_printer; "
                 "systemctl start klipper")

    def state():
        info = pad.api("/printer/info")
        return info["state"], info["state_message"]

    def wait(what, test):
        try:
            pad.until(what, test, 180)
        except SystemExit:
            say(f"Klipper says: {state()}\n" + pad.ssh("journalctl -b -u klipper -q -o cat | tail -n 8; "
                                                       "tail -n 40 ~/printer_data/logs/klippy.log"))
            raise
    pad.ssh(f"cp {folder}/printer.cfg /tmp/printer.cfg")
    printer = ("[include fluidd.cfg]\n[mcu]\nserial: /tmp/test_printer\n"
               "[printer]\nkinematics: none\nmax_velocity: 300\nmax_accel: 1000\n")
    klipper(printer + "[mcu rpi]\nserial: /tmp/klipper_host_mcu")
    wait("Klipper to be ready with the accelerometer's helper", lambda: state()[0] == "ready")
    say("ok: Klipper works together with the accelerometer's helper")
    klipper(printer + "[include accelerometer.cfg]")
    wait("Klipper to look for the sensor", lambda: "Unable to open spi device" in state()[1])
    say("ok: the accelerometer settings are right, only the sensor itself is missing here")
    # The pad's temperature, from a made-up sensor because this machine has none
    pad.ssh(f"echo 53000 > /tmp/heat; sed s,/sys/class/thermal/thermal_zone0/temp,/tmp/heat, "
            f"{folder}/temperatures.cfg > {folder}/test.cfg")
    # A plugin of the user, and one that tries to replace a part of Klipper
    pad.ssh("cd ~/printer_data/plugins/klipper; echo 'raise Exception(1)' > bed_mesh.py; "
            "printf 'def load_config(config):\\n    return config.getint(\"number\")\\n' > my_plugin.py")
    klipper(printer.replace("fluidd.cfg", "mainsail.cfg") + "[include test.cfg]\n[my_plugin]\nnumber: 7")
    wait("Klipper to be ready with a plugin", lambda: state()[0] == "ready")
    heat = pad.api("/printer/objects/query?temperature_sensor%20pad")["status"]["temperature_sensor pad"]
    need(heat["temperature"] == 53, "a plugin works, and Klipper reports the pad's temperature")
    need(pad.ssh("test -L ~/klipper/klippy/extras/bed_mesh.py || echo own") == "own",
         "a plugin cannot replace a part of Klipper")
    pad.ssh(f"rm {folder}/test.cfg ~/printer_data/plugins/klipper/*; cp /tmp/printer.cfg {folder}/printer.cfg")
    pad.sudo("systemctl stop test-printer; systemctl restart klipper_mcu klipper")
    need(pad.ssh("test -e ~/klipper/klippy/extras/my_plugin.py || echo gone") == "gone", "a removed plugin is gone")
    result = pad.ssh(SHAPER)
    say("Input shaper calculation:\n" + result)
    need(40 < float(result.split()[-1]) < 70, "Klipper calculates the right input shaper")


def check_usb_stick(pad):
    """No exFAT here: the pad's exFAT module only fits the pad's own kernel."""
    print_file = pad.work / "café.gcode"
    print_file.write_text("G28\n" * 1000)
    for kind, device in (("vfat", "sda1"), ("ntfs", "sda")):
        stick = pad.work / f"{kind}.img"
        with stick.open("wb") as f:
            f.truncate(64 << 20)
        if kind == "vfat":          # one partition, as on most sticks
            subprocess.run(["sfdisk", "-q", str(stick)], input="2048,,c\n", text=True, check=True)
            subprocess.run(["mkfs.vfat", "-F", "32", "-n", "PRINTS", "--offset", "2048", str(stick), "64512"],
                           check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["mcopy", "-i", f"{stick}@@1M", str(print_file), "::"], check=True,
                           env={**os.environ, "LC_ALL": "C.UTF-8"})
        else:                       # no partitions
            subprocess.run(["mkntfs", "-F", "-Q", "-q", str(stick)], check=True, stdout=subprocess.DEVNULL)
        folder = f"/media/usb-{device}"
        pad.hardware("blockdev-add", driver="raw", **{"node-name": kind},
                     file={"driver": "file", "filename": str(stick)})
        pad.hardware("device_add", driver="usb-storage", bus="usb.0", id=f"stick-{kind}", drive=kind,
                     removable=True)
        pad.until(f"the {kind} stick to appear", lambda: pad.ssh(f"findmnt -no FSTYPE {folder}") == kind, 60)
        need("ro" in pad.ssh(f"findmnt -no OPTIONS {folder}").split(","), f"a {kind} stick is opened read-only")
        if kind == "vfat":
            need(pad.ssh(f"cat {folder}/café.gcode | wc -c") == "4000", "its files can be read")
        pad.until("HelixScreen to see the stick", lambda: pad.ssh(
            f"journalctl -b -u helixscreen -q -o cat | grep 'Drive inserted.*{folder}'"), 60)
        pad.hardware("device_del", id=f"stick-{kind}")
        pad.until("the stick to be gone", lambda: pad.ssh(
            f"findmnt {folder} || test -e /dev/sda || echo gone") == "gone", 60)
        say(f"ok: HelixScreen sees a {kind} stick, and it can be pulled out")
    need(pad.ssh("systemctl --failed --plain --no-legend | grep usb; true") == "", "nothing failed because of it")


def check_choices(pad):
    """Mainsail and KlipperScreen, chosen the way a user does it: by saving the file in the web page."""
    def choose(text):
        subprocess.run(["curl", "-fsS", "-F", "root=config", "-F", "file=@-;filename=sonicpad.conf",
                        "-o", "/dev/null", f"http://127.0.0.1:{pad.web_port}/server/files/upload"],
                       input=text.encode(), check=True)

    def page():
        with urllib.request.urlopen(f"http://127.0.0.1:{pad.web_port}/", timeout=10) as r:
            return r.read().decode().lower()

    def active(name):
        return pad.ssh(f"systemctl is-active {name}", check=False) == "active"
    choose("web: mainsail\ntouchscreen: klipperscreen\n")
    pad.until("Mainsail to open", lambda: "<title>mainsail" in page(), 60)
    pad.until("KlipperScreen to start", lambda: active("KlipperScreen") and not active("helixscreen"), 60)
    try:
        pad.until("KlipperScreen to connect", lambda: pad.ssh(
            "grep -i 'websocket.*open\\|connected' ~/printer_data/logs/KlipperScreen.log"), 180)
        time.sleep(45)
        pad.screenshot(pad.folder / "klipperscreen.png")
    finally:
        say("KlipperScreen log:\n" + pad.ssh(
            "journalctl -b -u KlipperScreen --no-pager -o cat | tail -n 40 | cut -c1-200; "
            "tail -n 40 ~/printer_data/logs/KlipperScreen.log | cut -c1-200; "
            "grep '(EE)' /var/log/Xorg.0.log", check=False))
    need(pad.ssh("systemctl show -p NRestarts --value KlipperScreen") == "0", "KlipperScreen stays up")
    need((pad.folder / "klipperscreen.png").stat().st_size > 8000, "KlipperScreen draws a picture")
    need("Traceback" not in pad.ssh("cat ~/printer_data/logs/KlipperScreen.log"), "without errors")
    pad.ssh("DISPLAY=:0 xset dpms force off")
    need("Monitor is Off" in pad.ssh("DISPLAY=:0 xset -q"), "the screen can go to sleep")
    say("Memory with KlipperScreen:\n" + pad.ssh("free -m; ps -eo rss,args --sort=-rss | head -n 6 | cut -c1-110"))
    pad.sudo("systemctl restart sonicpad-choose")
    need(active("KlipperScreen"), "saving the same choice again changes nothing")
    choose("web: mainsial\ntouchscreen:\n")
    pad.until("a typing error to give the normal programs",
              lambda: "fluidd" in page() and active("helixscreen") and not active("KlipperScreen"), 60)
    pad.ssh("cp /usr/share/sonicpad/config/sonicpad.conf ~/printer_data/config/")
    say("ok: Mainsail and KlipperScreen can be chosen, and a typing error does no harm")

    cameras = pad.api("/server/webcams/list")["webcams"]
    need([c["name"] for c in cameras] == ["Camera"], "the camera is set up")
    # Settings that are ready but off
    pad.ssh("cd ~/printer_data && cp config/moonraker.conf /tmp/ && echo '[include homeassistant.conf]' "
            ">> config/moonraker.conf && printf '[home_assistant]\\ntoken: example\\n' > moonraker.secrets "
            "&& echo > config/mobileraker.conf")
    pad.sudo("systemctl restart moonraker; systemctl start mobileraker")
    info = pad.until("Moonraker with a Home Assistant plug", lambda: pad.api("/server/info"))
    need("power" in info["components"] and not info["failed_components"], "a Home Assistant plug can be added")
    pad.until("Mobileraker to connect", lambda: "connected" in pad.ssh(
        "cat ~/printer_data/logs/mobileraker.log").lower(), 120)
    need(active("mobileraker"), "Mobileraker runs once it has a settings file")
    pad.sudo("systemctl stop mobileraker")
    pad.ssh("cd ~/printer_data && rm moonraker.secrets config/mobileraker.conf && cp /tmp/moonraker.conf config/")
    pad.sudo("systemctl restart moonraker")
    pad.until("Moonraker", lambda: pad.api("/server/info"))


def test_start(pad):
    pad.flash()
    pad.on()
    pad.ready()
    check_services(pad)
    failed = pad.ssh("systemctl --failed --plain --no-legend | cut -d' ' -f1").split()
    say(f"units that failed: {failed or 'none'}")
    # The emulated machine has none of the pad's chips, so loading their drivers fails.
    need(set(failed) <= {"systemd-modules-load.service"}, "no unexpected failures")
    need(pad.ssh("findmnt -no FSTYPE /rom") == "squashfs", "the system is read-only")
    need(pad.ssh("findmnt -no FSTYPE /") == "overlay", "changes go to memory")
    need(pad.ssh("findmnt -no FSTYPE /data; findmnt -no FSTYPE /persist").split() == ["ext4", "ext4"],
         "files and settings are on the storage")
    with urllib.request.urlopen(f"http://127.0.0.1:{pad.web_port}/", timeout=10) as r:
        need(b"luidd" in r.read(), "Fluidd opens")
    info = pad.api("/server/info")
    say(f"Moonraker: {info}")
    need(not info["failed_components"], "every part of Moonraker loaded")
    need("timelapse" in info["components"], "timelapse is there")
    need(not info["warnings"], "Moonraker has no warnings")
    pid = pad.ssh("systemctl show -p MainPID --value klipper")
    subprocess.run(["curl", "-fsS", "-X", "POST", "-o", "/dev/null",
                    f"http://127.0.0.1:{pad.web_port}/machine/services/restart?service=klipper"], check=True)
    pad.until("Klipper to restart", lambda: pad.ssh("systemctl show -p MainPID --value klipper") not in (pid, "0"), 60)
    say("ok: Fluidd can restart Klipper")
    need("Unable to open config" not in pad.ssh("tail -n 50 ~/printer_data/logs/klippy.log"),
         "Klipper reads its settings")
    say(pad.ssh("free -m; df -h / /data /persist; systemd-analyze | head -n 1"))
    say("Using most memory:\n" + pad.ssh("ps -eo rss,args --sort=-rss | head -n 12 | cut -c1-110"))

    check_accelerometer(pad)

    check_usb_stick(pad)

    # Uploading through the web page, as a slicer does
    subprocess.run(["curl", "-fsS", "-F", "file=@-;filename=test.gcode", "-o", "/dev/null",
                    f"http://127.0.0.1:{pad.web_port}/server/files/upload"],
                   input=b"G28\n" * 3000000, check=True)
    need(pad.ssh("stat -c %s ~/printer_data/gcodes/test.gcode") == "12000000", "a 12 MB upload arrives")
    video = ("cd /tmp && for i in 1 2 3 4 5; do ffmpeg -v error -y -f lavfi -i color=red:s=640x480 "
             "-frames:v 1 frame00000$i.jpg; done && ffmpeg -v error -y -r 5 -i frame%6d.jpg "
             "-vcodec libx264 -pix_fmt yuv420p out.mp4 && stat -c %s out.mp4")
    need(int(pad.ssh(video)) > 500, "a timelapse video can be made")
    need("Usage" in pad.ssh("brightness -h 2>&1; true") or pad.ssh("command -v brightness"),
         "the brightness tool is there")
    pad.until("the touchscreen program to draw", lambda: pad.ssh(
        "journalctl -b -u helixscreen --no-pager -q -o cat | tail -n 1"), 120)
    time.sleep(60)
    pad.screenshot(pad.folder / "touchscreen.png")
    say("Touchscreen log:\n" + pad.ssh("journalctl -b -u helixscreen --no-pager -o cat "
                                      "| grep -v 'No draw buffer' | head -n 70 | cut -c1-200"))
    need(pad.ssh("systemctl show -p NRestarts --value helixscreen") == "0", "the touchscreen program stays up")
    need((pad.folder / "touchscreen.png").stat().st_size > 8000, "there is a picture on the screen")

    check_choices(pad)

    # Settings that must stay, and changes that must go
    mac, host_key = pad.ssh("cat /etc/wifi/xr_wifi.conf"), pad.ssh("cat /etc/ssh/ssh_host_ed25519_key.pub")
    ident = pad.ssh("cat /etc/machine-id")
    need(len(mac) == 17 and mac.startswith("02:"), "the pad made its own Wi-Fi address")
    pad.sudo("hostnamectl set-hostname testpad; timedatectl set-timezone Pacific/Auckland; "
             "nmcli connection add type wifi ifname '*' con-name testnet ssid testnet "
             "wifi-sec.key-mgmt wpa-psk wifi-sec.psk example-only > /dev/null; "
             "echo gone > /usr/share/gone; echo sonic:changed | chpasswd")
    pad.ssh("echo '# mine' >> ~/printer_data/config/printer.cfg", password="changed")
    time.sleep(8)
    pad.sudo("systemctl reboot", check=False, password="changed")
    pad.wait_off()
    pad.on()
    pad.ready("changed")
    need(pad.ssh("hostname", password="changed") == "testpad", "the name was kept")
    need("Auckland" in pad.ssh("readlink /etc/localtime", password="changed"), "the time zone was kept")
    need("testnet" in pad.sudo("nmcli -g NAME connection", password="changed"), "the Wi-Fi network was kept")
    need(pad.ssh("cat /etc/wifi/xr_wifi.conf", password="changed") == mac, "the Wi-Fi address was kept")
    need(pad.ssh("cat /etc/ssh/ssh_host_ed25519_key.pub", password="changed") == host_key, "the SSH identity was kept")
    need(pad.ssh("cat /etc/machine-id", password="changed") == ident, "the machine id was kept")
    need("# mine" in pad.ssh("cat ~/printer_data/config/printer.cfg", password="changed"), "printer settings were kept")
    need(pad.ssh("ls /usr/share/gone 2>&1; true", password="changed").endswith("No such file or directory"),
         "changes to the system are gone")
    pad.ssh("dbus-send --system --print-reply --dest=org.freedesktop.login1 /org/freedesktop/login1 "
            "org.freedesktop.login1.Manager.PowerOff boolean:false", check=False, password="changed")
    pad.wait_off()
    say("ok: the pad turns itself off when the touchscreen or Fluidd asks")
    for part in ("rootfs_data", "UDISK"):
        need(fsck(pad.partition_file(part), "-fn").returncode == 0, f"{part} is clean")


def send_update(pad):
    bundle = next(pad.folder.glob("sonicpad-debian-update-*.tar"))
    subprocess.run(["sshpass", "-p", PASSWORD, "scp", "-q", "-P", str(pad.ssh_port),
                    "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                    str(bundle), "sonic@127.0.0.1:printer_data/update.tar"], check=True)


def install(pad):
    say(pad.sudo("sonicpad-update /home/sonic/printer_data/update.tar 2>&1", check=False))
    pad.wait_off()


def test_update(pad):
    pad.flash()
    pad.on()
    pad.ready()
    need(pad.slot() == ("A", "A"), "a flashed pad starts from slot A")
    send_update(pad)
    pad.ssh("head -c 1000000 printer_data/update.tar > printer_data/half.tar")
    need("not an update file" in pad.sudo("sonicpad-update /home/sonic/printer_data/half.tar 2>&1; true"),
         "a half download is refused")
    need(pad.slot() == ("A", "A"), "and nothing changed")
    install(pad)
    need(pad.slot() == ("B", "B"), "the next start uses slot B")

    say("The update fails: the power goes before it is confirmed")
    pad.on()
    pad.ready()
    need("B" in pad.sudo("sonicpad-update --status").splitlines()[0], "the new system runs in slot B")
    need(pad.slot() == ("A", "A"), "until it is confirmed, the way back is set")
    pad.cut()
    pad.on()
    pad.ready()
    status = pad.sudo("sonicpad-update --status")
    need("slot A" in status and "Last update failed" in status, "the pad is back on the old system")

    say("The update fails: a program does not work")
    pad.sudo("sonicpad-update --switch", check=False)
    pad.wait_off()
    pad.on()
    pad.ready()
    pad.sudo("systemctl stop moonraker")
    pad.wait_off(1200)
    need(pad.slot() == ("A", "A"), "after 10 minutes the pad goes back by itself")

    say("The update works")
    pad.on()
    pad.ready()
    pad.sudo("sonicpad-update --switch", check=False)
    pad.wait_off()
    pad.on()
    pad.ready()
    pad.until("the update to be confirmed", lambda: "being tried" not in pad.sudo("sonicpad-update --status"), 600)
    need(pad.slot() == ("B", "B"), "slot B is now the normal one")
    pad.cut()
    pad.on()
    pad.ready()
    need("slot B" in pad.sudo("sonicpad-update --status").splitlines()[0], "and stays that way after a power cut")
    pad.cut()


# Keeps the storage busy: a log, settings that are replaced, large files
BUSY = """nohup sh -c 'i=0; while :; do i=$((i+1));
echo "line $i" >> ~/printer_data/logs/busy.log;
{ echo "start $i"; seq 1 400; echo "end $i"; } > ~/printer_data/config/busy.new;
sync ~/printer_data/config/busy.new; mv ~/printer_data/config/busy.new ~/printer_data/config/busy.cfg;
head -c 3000000 /dev/urandom > ~/printer_data/gcodes/busy$((i%5)).gcode; done' > /dev/null 2>&1 &"""


def whole(text):
    lines = text.split("\n")
    return len(lines) == 403 and lines[0].split()[1:] == lines[401].split()[1:] and lines[400] == "400"


def test_powercut(pad, rounds=14):
    pad.flash()
    pad.on()
    pad.ready()
    pad.ssh(BUSY)
    time.sleep(20)
    pad.cut()
    rng = random.Random(4)
    for i in range(1, rounds + 1):
        pad.on()
        if i % 3 == 0:      # while in use
            pad.ready()
            pad.ssh(BUSY)
            pause = rng.uniform(5, 40)
        else:               # while starting
            pause = rng.uniform(4, 60)
        time.sleep(pause)
        pad.cut()
        say(f"power cut {i} of {rounds}, {pause:.0f} s after {'use began' if i % 3 == 0 else 'turning on'}")
    pad.on()
    pad.ready()
    check_services(pad)
    need(whole(pad.ssh("cat ~/printer_data/config/busy.cfg") + "\n"), "the file being replaced is whole")
    need(pad.ssh("findmnt -no FSTYPE /data; findmnt -no FSTYPE /persist").split() == ["ext4", "ext4"], "all storage is in use")
    say(pad.ssh("journalctl -b -k --no-pager -o cat | grep sonicpad: || true"))
    pad.sudo("systemctl poweroff", check=False)
    pad.wait_off()
    for part in ("rootfs_data", "UDISK"):
        need(fsck(pad.partition_file(part), "-fn").returncode == 0, f"{part} is clean")


def entries(log):
    """The writes recorded by the emulator: (sector, flags, data)."""
    with open(log, "rb") as f:
        magic, version, count, size = struct.unpack("<QQQI", f.read(28))
        assert magic == 0x6A736677736872 and version == 1
        f.seek(size)
        for _ in range(count):
            sector, sectors, flags, length = struct.unpack("<QQQQ", f.read(size)[:32])
            data = b"" if flags & 4 else f.read(sectors * size)
            yield sector * size // SECTOR, flags, sectors * size, data


def test_replay(pad, points=240):
    pad.flash()
    pad.on()
    pad.ready()
    send_update(pad)
    pad.sudo("systemctl poweroff", check=False)
    pad.wait_off()
    before = pad.work / "before.img"
    subprocess.run(["cp", "--sparse=always", str(pad.disk), str(before)], check=True)

    pad.on(record=True)
    pad.ready()
    pad.ssh(BUSY)
    pad.sudo("for i in 1 2 3; do hostnamectl set-hostname pad$i; sleep 6; done")
    say("Recording an update while the pad is busy")
    install(pad)
    total = sum(1 for _ in entries(pad.log))
    say(f"{total} writes recorded, {pad.log.stat().st_size >> 20} MB")

    # Play them back. At each chosen point the power goes: everything before the
    # last flush is safe, of the rest each write may or may not have made it.
    os.replace(before, pad.disk)
    good = {f: (pad.folder / f).read_bytes() for f in ("boot.img", "rootfs.squashfs")}
    rng = random.Random(7)
    chosen = set(rng.sample(range(1, total), min(points, total - 1)))
    # Look extra closely at the writes to the boot settings
    first, last = pad.parts["env"][1], pad.parts["env-redund"][1] + pad.parts["env-redund"][2]
    for i, (sector, *_rest) in enumerate(entries(pad.log), 1):
        if first <= sector < last:
            chosen |= {i, i + 1}
    checked, slots, pending = 0, {"A": 0, "B": 0}, []
    with open(pad.disk, "r+b") as d:
        def put(sector, data):
            d.seek(sector * SECTOR)
            d.write(data)
        for i, (sector, flags, _, data) in enumerate(entries(pad.log), 1):
            if flags & 1:               # flush: all earlier writes are safe
                for w in pending:
                    put(*w)
                pending = []
            if data:
                if flags & 2:           # written straight through
                    put(sector, data)
                else:
                    pending.append((sector, data))
            if i not in chosen:
                continue
            undo = []
            for s, block in rng.sample(pending, rng.randint(0, len(pending))):
                d.seek(s * SECTOR)
                undo.append((s, d.read(len(block))))
                put(s, block)
            d.flush()
            check_after_cut(pad, i, good, slots)
            for w in reversed(undo):
                put(*w)
            checked += 1
            if checked % 40 == 0:
                say(f"{checked} of {len(chosen)} power cuts checked")
    need(checked >= points * 0.9, f"{checked} power cuts, always a slot that starts and storage "
         f"that repairs itself (old system {slots['A']} times, new system {slots['B']} times)")
    need(slots["B"] > 0, "the recording includes the change of slot")


def check_after_cut(pad, i, good, slots):
    boot, root = pad.slot()
    need_quiet(boot == root, i, "kernel and system come from different slots")
    slots[root] += 1
    need_quiet(pad.read(f"boot{boot}", len(good["boot.img"])) == good["boot.img"], i, "the kernel is damaged")
    if root == "B":     # slot A is never written, so checking B is enough
        need_quiet(pad.read("rootfsB", len(good["rootfs.squashfs"])) == good["rootfs.squashfs"],
                   i, "the system is damaged")
    for part in ("rootfs_data", "UDISK"):
        if part == "UDISK" and i % 4:   # large, so every fourth time
            continue
        file = pad.partition_file(part)
        first = fsck(file, "-p")
        need_quiet(first.returncode < 4, i, f"{part} needs a repair by hand:\n{first.stdout}")
        need_quiet(fsck(file, "-fn").returncode == 0, i, f"{part} is still damaged after the check")
        name = "sonicpad-debian/files/etc/hostname" if part == "rootfs_data" else \
            "sonicpad-debian/printer_data/config/busy.cfg"
        text = subprocess.run(["debugfs", "-R", f"cat /{name}", str(file)],
                              capture_output=True, text=True).stdout
        ok = text.strip() in ("sonicpad", "pad1", "pad2", "pad3") if part == "rootfs_data" \
            else (not text or whole(text))
        need_quiet(ok, i, f"{name} is not whole: {text[:80]!r}")


def need_quiet(condition, i, text):
    if not condition:
        raise SystemExit(f"FAILED: power cut after write {i}: {text}")


if __name__ == "__main__":
    tests = {"start": test_start, "update": test_update, "powercut": test_powercut, "replay": test_replay}
    if len(sys.argv) != 3 or sys.argv[1] not in tests:
        sys.exit(__doc__)
    pad = Pad(sys.argv[2], sys.argv[1])
    try:
        tests[sys.argv[1]](pad)
        say("PASSED")
    except BaseException:
        if pad.console.exists():
            pad.explain()
        raise
    finally:
        if pad.vm and pad.vm.poll() is None:
            pad.cut()
        if pad.console.exists():
            shutil.copy(pad.console, pad.folder / f"console-{sys.argv[1]}.txt")
