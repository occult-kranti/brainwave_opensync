"""Offline-tested bounded archive source provider; no network or file writes.
The caller supplies an authorized binary opener and original guard. This does
not alter the pinned restore script or any floor. Integrate by explicitly adding
a reviewed partition-provider argument to the pinned replay and repinning it.
"""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZIP_STORED
from collections.abc import Mapping
import re

ROOT_FLOOR=15_470_000_000
MARGIN=32_000_000
MAX_ARCHIVE=50_332_234
MAX_MEMBER=50_331_648
READ_BLOCK=1<<20

def need(condition, message):
    if not condition:
        raise ValueError(message)

def require_space(free_bytes, output_remaining, disk_stage=0):
    need(type(output_remaining) is int and output_remaining >= 0, "remaining")
    need(type(disk_stage) is int and disk_stage >= 0, "staging")
    need(type(free_bytes) is int and free_bytes >= ROOT_FLOOR + MARGIN + output_remaining + disk_stage,
         "insufficient protected free disk")

def exact_archive(opener, record, gate):
    size=record["remote_raw_file_size"]
    need(type(size) is int and 0<size<=MAX_ARCHIVE, "archive bound")
    gate()
    raw=BytesIO()
    h=sha256()
    with closing(opener(record)) as stream:
        remaining=size
        while remaining:
            gate()
            b=stream.read(min(READ_BLOCK,remaining))
            need(isinstance(b,bytes) and 0<len(b)<=remaining, "truncated/oversize archive")
            raw.write(b)
            h.update(b)
            remaining-=len(b)
        need(stream.read(1)==b"", "extra archive bytes")
    need(h.hexdigest()==record["remote_archive_sha256"], "archive digest mismatch")
    try:
        with ZipFile(raw) as z:
            hits=[x for x in z.infolist() if x.filename==record["member"]]
            need(len(hits)==1, "ambiguous ZIP member")
            f=hits[0]
            need(f.compress_type==ZIP_STORED and not f.is_dir() and f.file_size==record["logical_length"] and
                 0<f.file_size<=MAX_MEMBER and f.compress_size==f.file_size, "member bound/type")
            gate()
            # ZipExtFile validates CRC at EOF. This read is bounded; no extraction or execution.
            b=z.read(f)
            need(len(b)==f.file_size and sha256(b).hexdigest()==record["member_sha256"], "member digest mismatch")
            gate()
            return b
    finally:
        raw.close()

def sequential_parts(records, opener, gate, *, expected_count, expected_original_size,
                     expected_original_sha):
    """Yield only authenticated complete members, one archive at a time.
    Caller must use one exclusive partial output and promote ONLY after iterator
    exhaustion, original aggregate SHA, final MP4 SHA/size and guarded readback pass.
    opener is injected; no URLs or secrets are accepted or logged by this module.
    gate is injected and must include unchanged original resource guard plus
    require_space(actual_free, remaining_output, existing_pending_disk_stage).
    """
    need(type(expected_count) is int and 1<=expected_count<=1024, "expected count")
    need(type(expected_original_size) is int and expected_original_size>0 and isinstance(expected_original_sha,str) and re.fullmatch(r"[0-9a-f]{64}",expected_original_sha), "expected original receipt")
    need(isinstance(records,(list,tuple)) and len(records)==expected_count, "part count")
    need(all(isinstance(r,Mapping) and r["part"]==i for i,r in enumerate(records,1)), "part order")
    need(sum(r["logical_length"] for r in records)==expected_original_size, "logical length mismatch")
    h=sha256()
    n=0
    for record in records:
        b=exact_archive(opener,record,gate)
        h.update(b)
        n+=len(b)
        yield b
        del b
    gate()
    need(n==expected_original_size and h.hexdigest()==expected_original_sha, "original digest mismatch")
