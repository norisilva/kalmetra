# Builds the Windows program into dist/Kalmetra: python -m PyInstaller packaging/windows/kalmetra.spec
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parents[1]
notices = [(str(root / name), ".") for name in ("LICENSE", "NOTICE")]
notices += [(str(root / "third_party_licenses"), "third_party_licenses"),
            (str(Path(sys.base_prefix) / "LICENSE.txt"), "third_party_licenses/python")]
# Every bundled package's metadata, which carries its license, and the version the update check reads.
metadata = copy_metadata("kalmetra", recursive=True)

analysis = Analysis(
    [str(root / "kalmetra" / "__main__.py")],
    datas=collect_data_files("kalmetra") + metadata + notices,
    excludes=["tkinter", "unittest", "pydoc", "test"],
)
program = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="Kalmetra",
    console=True,
)
COLLECT(program, analysis.binaries, analysis.datas, name="Kalmetra")
