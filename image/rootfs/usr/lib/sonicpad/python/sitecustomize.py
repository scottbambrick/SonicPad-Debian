"""Correct the clock resolution reported by the Sonic Pad's kernel.

It claims the monotonic clock ticks once every 547 seconds. Python's asyncio
believes that and lets every timer due in the next nine minutes go off at
once, which breaks Moonraker's connections. Found and first fixed by
Teichoui/SonicPad-Debian.
"""
import time
import types

_original = time.get_clock_info


def _get_clock_info(name):
    info = _original(name)
    if name == "monotonic" and info.resolution > 0.001:
        info = types.SimpleNamespace(
            implementation=info.implementation, monotonic=info.monotonic,
            adjustable=info.adjustable, resolution=1e-6)
    return info


time.get_clock_info = _get_clock_info
