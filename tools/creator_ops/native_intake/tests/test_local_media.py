"""Local text fixtures only."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from opensync import local_media as lm


def sha(data):
    return hashlib.sha256(data).hexdigest()


class LocalMediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "sample.txt"
        self.data = b"abcdefghij"
        self.path.write_bytes(self.data)
        self.receipt = lm.fingerprint(self.path, 4)

    def test_format_and_ranges(self):
        self.assertEqual(self.receipt, {
            "bytes": 10, "sha256": sha(self.data), "block_size": 4,
            "blocks": [sha(b"abcd"), sha(b"efgh"), sha(b"ij")],
        })
        self.assertEqual(lm.fingerprint(str(self.path))["block_size"], 4 * 1024**2)
        for offset in range(10):
            for n in range(1, 11-offset):
                self.assertEqual(lm.source_range(self.path, self.receipt, offset, n),
                                 self.data[offset:offset+n])

    def test_bounds(self):
        for block in (0, -1, 4*1024**2+1, 1.0, None, True):
            with self.assertRaises(ValueError):
                lm.fingerprint(self.path, block)
        for offset, n in ((-1, 1), (10, 1), (8, 3), (0, 0), (0, -1), (0, True),
                          (False, 1), (0.5, 1), (0, 4*1024**2+1)):
            with self.assertRaises(ValueError):
                lm.source_range(self.path, self.receipt, offset, n)
        for bad in (None, {}, {"block_size": -1}, {"blocks": []}, {"sha256": "x"},
                    {"bytes": 10.0}, {"blocks": [None]*3}, {"sha256": sha(b"x")}):
            receipt = dict(self.receipt, **bad) if bad else bad
            with self.assertRaises(ValueError):
                lm.source_range(self.path, receipt, 0, 10)

    def test_regular_nonempty_leaf(self):
        link = self.path.with_name("link")
        link.symlink_to(self.path)
        for bad in (link, self.path.parent, self.path.with_name("missing")):
            with self.assertRaises(ValueError):
                lm.fingerprint(bad)
            with self.assertRaises(ValueError):
                lm.source_range(bad, self.receipt, 0, 1)
        self.path.write_text("")
        with self.assertRaises(ValueError):
            lm.fingerprint(self.path)

    def test_full_block_edges_and_size(self):
        self.path.write_bytes(b"Xbcdefghij")
        with self.assertRaisesRegex(ValueError, "block changed"):
            lm.source_range(self.path, self.receipt, 3, 2)
        self.path.write_bytes(self.data+b"k")
        with self.assertRaisesRegex(ValueError, "source changed"):
            lm.source_range(self.path, self.receipt, 0, 1)

    def test_range_reads_only_touched_blocks(self):
        with patch.object(lm, "_read", wraps=lm._read) as read:
            self.assertEqual(lm.source_range(self.path, self.receipt, 7, 2), b"hi")
            self.assertEqual([call.args[1] for call in read.call_args_list], [4, 2])

    def test_same_size_replacement_during_read(self):
        replacement = self.path.with_name("other")
        read = lm._read
        def replace(fd, n):
            data = read(fd, n)
            if replacement.exists():
                os.replace(replacement, self.path)
            return data
        for call in (lambda: lm.fingerprint(self.path, 4),
                     lambda: lm.source_range(self.path, self.receipt, 0, 1)):
            replacement.write_bytes(self.data)
            with patch.object(lm, "_read", side_effect=replace), self.assertRaises(ValueError):
                call()

    def test_change_outside_requested_region_during_read(self):
        read = lm._read
        def change(fd, n):
            data = read(fd, n)
            self.path.write_bytes(b"abcdefghiX")
            os.utime(self.path, (1, 1))
            return data
        with patch.object(lm, "_read", side_effect=change), self.assertRaises(ValueError):
            lm.source_range(self.path, self.receipt, 0, 1)

    def test_short_read(self):
        with patch.object(lm.os, "read", return_value=b"x"), self.assertRaises(ValueError):
            lm.fingerprint(self.path)


if __name__ == "__main__":
    unittest.main()
