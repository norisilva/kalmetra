import sys


def default_output_id() -> str | None:
    """The identity of the output the system plays on by default, or None when it cannot tell."""
    return _windows_default_output() if sys.platform == "win32" else None


def _windows_default_output() -> str | None:
    # PortAudio only lists the outputs again after a restart; winmm answers for the present in about 40 us.
    import ctypes
    from ctypes import wintypes

    wave_mapper, preferred_get = 0xFFFFFFFF, 0x2000 + 21
    instance_id, instance_id_size = 0x0800 + 17, 0x0800 + 18
    ask = ctypes.WinDLL("winmm").waveOutMessage
    ask.argtypes, ask.restype = (ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p), wintypes.UINT

    device, flags, size = wintypes.DWORD(), wintypes.DWORD(), wintypes.ULONG()
    if ask(wave_mapper, preferred_get, ctypes.addressof(device), ctypes.addressof(flags)):
        return None
    if device.value == wave_mapper or ask(device.value, instance_id_size, ctypes.addressof(size), None):
        return None
    answer = ctypes.create_unicode_buffer(size.value // ctypes.sizeof(ctypes.c_wchar) + 1)
    return None if ask(device.value, instance_id, ctypes.addressof(answer), size.value) else answer.value or None
