"""Move a file without risking it.

On the same disk that's a rename. Between disks, the original is deleted only after the copy is checked.
"""
import hashlib
import os
import shutil

CHUNK = 8 * 1024 * 1024
SPARE = 2 * 1024 ** 3


class TransferError(Exception):
    pass


def _signature(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns


def _checksum(path):
    digest = hashlib.blake2b()
    with path.open("rb") as f:
        # Read from the disk itself, not from memory, so a bad write is noticed.
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        while block := f.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def _same_disk(src, folder):
    return src.stat().st_dev == folder.stat().st_dev


def move(src, dst):
    before = _signature(src)
    if dst.exists():
        raise FileExistsError(f"{dst.name} already exists in {dst.parent}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if _same_disk(src, dst.parent):
        src.rename(dst)
        return
    if shutil.disk_usage(dst.parent).free < before[0] + SPARE:
        raise TransferError("not enough free space")
    partial = dst.with_name(f".{dst.name[:200]}.partial")
    try:
        digest = hashlib.blake2b()
        with src.open("rb") as fin, partial.open("wb") as fout:
            while block := fin.read(CHUNK):
                digest.update(block)
                fout.write(block)
            fout.flush()
            os.fsync(fout.fileno())
        os.utime(partial, ns=(before[1], before[1]))
        if _checksum(partial) != digest.hexdigest():
            raise TransferError("the copy didn't match the original")
        if _signature(src) != before:
            raise TransferError("the file changed while it was being copied")
        if dst.exists():
            raise FileExistsError(f"{dst.name} already exists in {dst.parent}")
        partial.rename(dst)
    finally:
        partial.unlink(missing_ok=True)
    src.unlink()
