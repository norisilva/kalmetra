import os
import sys
from pathlib import Path

CLAIM_SUFFIX = ".claim"


class FileClaim:
    """Whoever holds the claim owns the file: the live writer or one recovery, never two at once."""

    def __init__(self, descriptor: int, path: Path) -> None:
        self._descriptor = descriptor
        self._path = path

    def release(self) -> None:
        if sys.platform == "win32":
            _unlock(self._descriptor)
            os.close(self._descriptor)
            _remove_quietly(self._path)  # fails harmlessly if another process has just opened it
        else:
            _remove_quietly(self._path)  # removed while still held, so nobody can claim a stale inode
            os.close(self._descriptor)


def try_claim(path: Path) -> FileClaim | None:
    claim_path = path.with_name(path.name + CLAIM_SUFFIX)
    descriptor = os.open(claim_path, os.O_RDWR | os.O_CREAT)
    try:
        _lock(descriptor)
        if not _still_names(claim_path, descriptor):
            raise OSError("claim file was replaced while locking")
    except OSError:
        os.close(descriptor)
        return None
    return FileClaim(descriptor, claim_path)


def _still_names(path: Path, descriptor: int) -> bool:
    # A previous owner may remove the file between our open and our lock (POSIX only; Windows forbids it).
    try:
        return os.path.samestat(os.stat(path), os.fstat(descriptor))
    except OSError:
        return False


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


if sys.platform == "win32":
    import msvcrt

    def _lock(descriptor: int) -> None:
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)

    def _unlock(descriptor: int) -> None:
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(descriptor: int) -> None:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
