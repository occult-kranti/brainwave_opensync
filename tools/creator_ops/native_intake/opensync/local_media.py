"""Stable local reads for the queue's existing SHA-256 receipt format."""
from contextlib import contextmanager
from hashlib import sha256
import os
import re
import stat

_CHUNK = 4 * 1024 * 1024
_MAX_BYTES = 256 * 1024**3
# Bound digest-list memory even when a caller requests tiny test blocks.
_MAX_BLOCKS = 1 << 20
_HEX = re.compile(r"[0-9a-f]{64}")


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _block_count(size, block):
    _check(type(block) is int and 0 < block <= _CHUNK, "block size")
    _check(type(size) is int and 0 < size <= _MAX_BYTES, "empty or oversized file")
    count = (size + block - 1) // block
    _check(count <= _MAX_BLOCKS, "too many blocks")
    return count


def _identity(info):
    _check(stat.S_ISREG(info.st_mode), "regular file required")
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def _stable(path):
    """Validate both directory entry and open descriptor for each operation."""
    name = os.fspath(path)
    try:
        before = _identity(os.lstat(name))
        flags = os.O_RDONLY
        for flag in ("O_NOFOLLOW", "O_NONBLOCK", "O_CLOEXEC", "O_BINARY"):
            flags |= getattr(os, flag, 0)
        fd = os.open(name, flags)
        try:
            _check(_identity(os.fstat(fd)) == before, "source changed before read")
            yield fd, before[2]
            _check(_identity(os.fstat(fd)) == before and
                   _identity(os.lstat(name)) == before, "source changed during read")
        finally:
            os.close(fd)
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise ValueError("missing or changed file") from exc


def _read(fd, count):
    # A short regular-file read is not safe to certify as a final block.
    data = os.read(fd, count)
    _check(len(data) == count, "short source read")
    return data


def fingerprint(path, block=_CHUNK):
    """Return byte length, whole-file digest and ordered block digests."""
    with _stable(path) as (fd, size):
        count = _block_count(size, block)
        whole = sha256()
        hashes = []
        for i in range(count):
            data = _read(fd, min(block, size - i * block))
            whole.update(data)
            hashes.append(sha256(data).hexdigest())
    return {"bytes": size, "sha256": whole.hexdigest(),
            "block_size": block, "blocks": hashes}


def source_range(path, receipt, offset, n):
    """Read only the complete blocks intersecting a requested byte range.

    A previous full fingerprint establishes the whole-file identity. Each
    dispatch verifies the covered blocks, including their unrequested edges.
    """
    _check(isinstance(receipt, dict), "invalid receipt")
    size, block = receipt.get("bytes"), receipt.get("block_size")
    count = _block_count(size, block)
    hashes, whole = receipt.get("blocks"), receipt.get("sha256")
    _check(isinstance(whole, str) and _HEX.fullmatch(whole)
           and isinstance(hashes, list) and len(hashes) == count, "invalid receipt")
    _check(type(offset) is int and type(n) is int and 0 <= offset < size
           and 0 < n <= _CHUNK and offset + n <= size, "range")
    end = offset + n
    first, last = offset // block, (end - 1) // block
    result = bytearray()
    with _stable(path) as (fd, actual):
        _check(actual == size, "source changed")
        os.lseek(fd, first * block, os.SEEK_SET)
        for i in range(first, last + 1):
            start = i * block
            data = _read(fd, min(block, size - start))
            _check(sha256(data).hexdigest() == hashes[i], "source block changed")
            result.extend(data[max(0, offset-start):min(block, end-start)])
    _check(len(result) == n, "short source range")
    if n == size:
        _check(sha256(result).hexdigest() == whole, "whole source changed")
    return bytes(result)


def read_small(path, limit=4*1024*1024):
    """Read a bounded receipt or JSON document using the same file identity checks."""
    with _stable(path) as (fd, size):
        _check(0 < size <= limit, "empty or oversized document")
        return _read(fd, size)
