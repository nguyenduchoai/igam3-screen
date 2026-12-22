# What psutil cannot read on macOS: chip temperature, CPU clock speed, CPU name, size of the internal disk,
# which card is the Wi-Fi.
# No administrator rights needed. Every function returns None / empty when the Mac does not answer.

import ctypes
import ctypes.util
import functools
import plistlib
import re
import struct
import subprocess
from xml.parsers.expat import ExpatError

# Temperature sensors of Apple Silicon are HID services (vendor page 0xff00, usage 5) answering temperature events
_HID_PAGE_APPLE_VENDOR, _HID_USAGE_TEMPERATURE_SENSOR = 0xFF00, 5
_HID_EVENT_TEMPERATURE = 15
_HID_FIELD_TEMPERATURE = _HID_EVENT_TEMPERATURE << 16
_CF_NUMBER_SINT32, _CF_STRING_UTF8 = 3, 0x08000100
_PLAUSIBLE_C = (5, 125)  # sensors that are switched off answer 0 or a negative value

_hid = None


class _HidTemperature:
    def __init__(self):
        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
        iokit = ctypes.CDLL(ctypes.util.find_library("IOKit"))
        void_p, int32, int64 = ctypes.c_void_p, ctypes.c_int32, ctypes.c_int64
        cf.CFStringCreateWithCString.restype = void_p
        cf.CFStringCreateWithCString.argtypes = [void_p, ctypes.c_char_p, ctypes.c_uint32]
        cf.CFNumberCreate.restype = void_p
        cf.CFNumberCreate.argtypes = [void_p, ctypes.c_long, void_p]
        cf.CFDictionaryCreate.restype = void_p
        cf.CFDictionaryCreate.argtypes = [void_p, ctypes.POINTER(void_p), ctypes.POINTER(void_p), ctypes.c_long,
                                          void_p, void_p]
        cf.CFArrayGetCount.restype = ctypes.c_long
        cf.CFArrayGetCount.argtypes = [void_p]
        cf.CFArrayGetValueAtIndex.restype = void_p
        cf.CFArrayGetValueAtIndex.argtypes = [void_p, ctypes.c_long]
        cf.CFRelease.argtypes = [void_p]
        iokit.IOHIDEventSystemClientCreate.restype = void_p
        iokit.IOHIDEventSystemClientCreate.argtypes = [void_p]
        iokit.IOHIDEventSystemClientSetMatching.argtypes = [void_p, void_p]
        iokit.IOHIDEventSystemClientCopyServices.restype = void_p
        iokit.IOHIDEventSystemClientCopyServices.argtypes = [void_p]
        iokit.IOHIDServiceClientCopyEvent.restype = void_p
        iokit.IOHIDServiceClientCopyEvent.argtypes = [void_p, int64, int32, int64]
        iokit.IOHIDEventGetFloatValue.restype = ctypes.c_double
        iokit.IOHIDEventGetFloatValue.argtypes = [void_p, int32]
        self.cf, self.iokit = cf, iokit

        def number(value):
            return cf.CFNumberCreate(None, _CF_NUMBER_SINT32, ctypes.byref(int32(value)))

        keys = (void_p * 2)(cf.CFStringCreateWithCString(None, b"PrimaryUsagePage", _CF_STRING_UTF8),
                            cf.CFStringCreateWithCString(None, b"PrimaryUsage", _CF_STRING_UTF8))
        values = (void_p * 2)(number(_HID_PAGE_APPLE_VENDOR), number(_HID_USAGE_TEMPERATURE_SENSOR))
        matching = cf.CFDictionaryCreate(None, keys, values, 2,
                                         ctypes.addressof(void_p.in_dll(cf, "kCFTypeDictionaryKeyCallBacks")),
                                         ctypes.addressof(void_p.in_dll(cf, "kCFTypeDictionaryValueCallBacks")))
        self.client = iokit.IOHIDEventSystemClientCreate(None)
        if not self.client:
            raise OSError("no HID event system")
        iokit.IOHIDEventSystemClientSetMatching(self.client, matching)

    def read(self):
        services = self.iokit.IOHIDEventSystemClientCopyServices(self.client)
        if not services:
            return []
        values = []
        try:
            for i in range(self.cf.CFArrayGetCount(services)):
                service = self.cf.CFArrayGetValueAtIndex(services, i)
                event = self.iokit.IOHIDServiceClientCopyEvent(service, _HID_EVENT_TEMPERATURE, 0, 0)
                if event:
                    values.append(self.iokit.IOHIDEventGetFloatValue(event, _HID_FIELD_TEMPERATURE))
                    self.cf.CFRelease(event)
        finally:
            self.cf.CFRelease(services)
        return values


def cpu_temperature():
    """Hottest temperature sensor of the chip in °C, or None (Intel Macs, or macOS refusing the reading)"""
    global _hid
    try:
        if _hid is None:
            _hid = _HidTemperature()
        values = [v for v in _hid.read() if _PLAUSIBLE_C[0] < v < _PLAUSIBLE_C[1]]
    except (OSError, AttributeError, ValueError, TypeError):
        _hid = False  # not available on this Mac: do not try again at every refresh
        return None
    return max(values) if values else None


def _output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


@functools.lru_cache(maxsize=1)  # a property of the chip: it never changes
def cpu_max_mhz():
    """Highest clock speed of the performance cores in MHz, or None (Intel Macs).
    psutil assumes the table is in Hz, but from the M4 on it is in kHz: 4512 MHz comes out as 4"""
    try:
        nodes = plistlib.loads(_output("ioreg", "-a", "-r", "-d1", "-n", "pmgr").encode())
        table = next(node["voltage-states5-sram"] for node in nodes if "voltage-states5-sram" in node)
        fastest = max(speed for speed, _voltage in struct.iter_unpack("<II", table))
    except (plistlib.InvalidFileException, ValueError, ExpatError, StopIteration, TypeError, struct.error):
        return None
    return fastest / (1e6 if fastest > 1e8 else 1e3) or None


def cpu_name():
    return _output("sysctl", "-n", "machdep.cpu.brand_string").strip()


def system_disk_bytes():
    """Size of the whole internal disk that holds the system (an APFS volume only reports its container)"""
    match = re.search(r"Disk Size:.*?\((\d+) Bytes\)", _output("diskutil", "info", "/"))
    return int(match[1]) if match else None


def network_cards():
    """(Wi-Fi device, [wired devices]) as macOS names them, for example ("en0", ["en4", "en5"])"""
    wifi, wired = "", []
    ports = re.findall(r"Hardware Port: (.+)\nDevice: (\S+)", _output("networksetup", "-listallhardwareports"))
    for port, device in ports:
        if port in ("Wi-Fi", "AirPort"):
            wifi = device
        elif re.search(r"ethernet|lan\b", port, re.I):
            wired.append(device)
    return wifi, wired


def system_language():
    """"vi" or "en": first language of this Mac user (background programs get no LANG variable)"""
    return "vi" if re.search(r'"?vi\b', _output("defaults", "read", "-g", "AppleLanguages").split(",")[0]) else "en"
