"""Writes the license notices of everything inside Kalmetra.exe to one text file, published next to it.

    python packaging/windows/notices.py dist/Kalmetra-notices.txt
"""
import re
import sys
from importlib.metadata import Distribution, PackageNotFoundError, distribution
from pathlib import Path

ROOT = Path(__file__).parents[2]
LICENSE_NAME = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.IGNORECASE)


def bundled(name: str, found: dict[str, Distribution]) -> dict[str, Distribution]:
    """The distribution and everything it needs, as the program bundles them (extras left out: main names the sound)."""
    try:
        package = distribution(name)
    except PackageNotFoundError:
        return found  # a requirement only for another platform or Python version
    key = package.metadata["Name"].lower()
    if key in found:
        return found
    found[key] = package
    for requirement in package.requires or []:
        if "extra ==" not in requirement:
            bundled(re.match(r"[A-Za-z0-9._-]+", requirement).group(0), found)
    return found


def license_texts(package: Distribution) -> list[str]:
    files = [file for file in package.files or [] if ".dist-info" in str(file) and LICENSE_NAME.search(file.name)]
    return [Path(package.locate_file(file)).read_text(encoding="utf-8", errors="replace") for file in files]


def section(title: str, texts: list[str]) -> str:
    return "\n".join([f"{'=' * 79}\n{title}\n{'=' * 79}", *texts, ""])


def main(target: Path) -> None:
    sections = [section("Kalmetra", [(ROOT / "LICENSE").read_text(encoding="utf-8"),
                                     (ROOT / "NOTICE").read_text(encoding="utf-8")])]
    for notice in sorted((ROOT / "third_party_licenses").iterdir()):
        sections.append(section(notice.stem, [notice.read_text(encoding="utf-8")]))
    sections.append(section(f"Python {sys.version.split()[0]}",
                            [(Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf-8")]))
    for key, package in sorted(bundled("sounddevice", bundled("kalmetra", {})).items()):
        if key != "kalmetra":
            declared = package.metadata.get("License-Expression") or package.metadata.get("License")
            texts = license_texts(package) or [f"License: {declared}"]
            sections.append(section(f"{package.metadata['Name']} {package.version}", texts))
    target.write_text("\n".join(sections), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
