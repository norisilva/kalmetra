import subprocess
import sys
from collections.abc import Callable
from pathlib import Path


def documents_folder() -> Path:
    """The user's Documents folder, wherever Windows keeps it (it may be moved, for example to OneDrive)."""
    if sys.platform != "win32":
        return Path.home() / "Documents"
    import ctypes
    import uuid
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [("data", ctypes.c_ubyte * 16)]

    documents = Guid()
    documents.data[:] = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7").bytes_le  # FOLDERID_Documents
    found = wintypes.LPWSTR()
    shell32, ole32 = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32")
    shell32.SHGetKnownFolderPath.argtypes = (ctypes.POINTER(Guid), wintypes.DWORD, wintypes.HANDLE,
                                             ctypes.POINTER(wintypes.LPWSTR))
    if shell32.SHGetKnownFolderPath(ctypes.byref(documents), 0, None, ctypes.byref(found)) != 0:
        return Path.home() / "Documents"
    try:
        return Path(found.value)
    finally:
        ole32.CoTaskMemFree(found)


def process_running(image_name: str, run: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> bool:
    """When the list cannot be read, the program is taken as running, so nothing touches its files."""
    try:
        listed = run(["tasklist", "/FI", f"IMAGENAME eq {image_name}", "/FO", "CSV", "/NH"], capture_output=True,
                     timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return True
    # Bytes, not text: tasklist answers in the console code page, which is not UTF-8.
    return f'"{image_name.lower()}"'.encode("ascii") in listed.stdout.lower()
