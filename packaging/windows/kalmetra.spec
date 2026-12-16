# Builds the portable Windows program, one file: python -m PyInstaller packaging/windows/kalmetra.spec
import sys
from importlib.metadata import version
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, copy_metadata
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

root = Path(SPECPATH).parents[1]
release = version("kalmetra")
numbers = (*map(int, release.split(".")), 0)
notices = [(str(root / name), ".") for name in ("LICENSE", "NOTICE")]
notices += [(str(root / "third_party_licenses"), "third_party_licenses"),
            (str(Path(sys.base_prefix) / "LICENSE.txt"), "third_party_licenses/python")]
# Every bundled package's metadata, which carries its license, and the version the update check reads.
metadata = (copy_metadata("kalmetra", recursive=True) + copy_metadata("kalmetra-dashboard")
            + copy_metadata("sounddevice", recursive=True))
# Shown in the file's Properties, so the download says what it is and which version.
properties = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Nori Silva"),
            StringStruct("FileDescription", "Kalmetra - F1 25 telemetry recorder"),
            StringStruct("FileVersion", release),
            StringStruct("LegalCopyright", "Copyright (c) 2026 Nori Silva. MIT License."),
            StringStruct("OriginalFilename", "Kalmetra.exe"),
            StringStruct("ProductName", "Kalmetra"),
            StringStruct("ProductVersion", release),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

analysis = Analysis(
    [str(root / "kalmetra" / "__main__.py")],
    datas=collect_data_files("kalmetra") + collect_data_files("kalmetra_dashboard") + metadata + notices,
    excludes=["tkinter", "unittest", "pydoc", "test"],
)


def needed(entries):
    # The sound package carries a PortAudio per system and processor, and some with ASIO, which has its own license.
    return [entry for entry in entries if "libportaudio" not in entry[0] or entry[0].endswith("libportaudio64bit.dll")]


EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    needed(analysis.binaries),
    needed(analysis.datas),
    name="Kalmetra",
    console=True,
    version=properties,
    icon=str(root / "packaging" / "windows" / "kalmetra.ico"),  # the brand mark, drawn at 16 to 256 px
)
