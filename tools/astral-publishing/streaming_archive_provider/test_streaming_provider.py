import unittest, io, zipfile, hashlib, struct
from streaming_provider import *
class Tests(unittest.TestCase):
    def fixture(self, chunks=(b"abc",b"def")):
        rows=[]; raw=[]
        for i,b in enumerate(chunks,1):
            s=io.BytesIO()
            with zipfile.ZipFile(s,"w",compression=zipfile.ZIP_STORED) as z:
                z.writestr("member",b)
            a=s.getvalue();raw.append(a)
            rows.append(dict(part=i, member="member",logical_length=len(b),remote_raw_file_size=len(a),
                remote_archive_sha256=hashlib.sha256(a).hexdigest(),member_sha256=hashlib.sha256(b).hexdigest()))
        kw=dict(expected_count=len(chunks),expected_original_size=sum(map(len,chunks)),
                expected_original_sha=hashlib.sha256(b"".join(chunks)).hexdigest())
        return rows,raw,kw
    def test_order_close(self):
        r,a,k=self.fixture()
        opened=[]; active=[]
        class Track(io.BytesIO):
            def close(self):active.remove(self);super().close()
        def opener(row):
            self.assertFalse(active)
            b=Track(a[row["part"]-1]);active.append(b);opened.append(row["part"]);return b
        g=sequential_parts(r,opener,lambda:None,**k)
        self.assertEqual(next(g),b"abc");self.assertEqual(opened,[1]);self.assertFalse(active)
        self.assertEqual(next(g),b"def");self.assertEqual(opened,[1,2]);self.assertFalse(active)
        with self.assertRaises(StopIteration):next(g)
    def test_bad_archive_sha(self):
        r,a,k=self.fixture();r[0]["remote_archive_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"archive digest"):list(sequential_parts(r,lambda x:io.BytesIO(a[x["part"]-1]),lambda:None,**k))
    def test_truncated_extra(self):
        r,a,k=self.fixture()
        for x in (a[0][:-1],a[0]+b"z"):
            with self.assertRaises(ValueError):list(sequential_parts(r,lambda _:io.BytesIO(x),lambda:None,**k))
    def test_member_sha(self):
        r,a,k=self.fixture();r[0]["member_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"member digest"):list(sequential_parts(r,lambda _:io.BytesIO(a[0]),lambda:None,**k))
    def test_crc_held_even_if_archive_sha_matches(self):
        r,a,k=self.fixture()
        z=bytearray(a[0]);off=30+len("member");z[off]^=1
        r[0]["remote_archive_sha256"]=hashlib.sha256(z).hexdigest()
        with self.assertRaises(zipfile.BadZipFile):list(sequential_parts(r,lambda _:io.BytesIO(z),lambda:None,**k))
    def test_aggregate(self):
        r,a,k=self.fixture();k["expected_original_sha"]="0"*64
        with self.assertRaisesRegex(ValueError,"original digest"):list(sequential_parts(r,lambda x:io.BytesIO(a[x["part"]-1]),lambda:None,**k))
    def test_order_and_guard(self):
        r,a,k=self.fixture();r.reverse()
        with self.assertRaisesRegex(ValueError,"part order"):list(sequential_parts(r,lambda _:self.fail("opened"),lambda:None,**k))
        require_space(ROOT_FLOOR+MARGIN+10,10)
        with self.assertRaisesRegex(ValueError,"protected"):require_space(ROOT_FLOOR+MARGIN+9,10)
        with self.assertRaisesRegex(ValueError,"stop"):
            list(sequential_parts(*self.fixture()[:1],lambda _:self.fail("opened"),lambda:(_ for _ in ()).throw(ValueError("stop")),**self.fixture()[2]))
unittest.main(verbosity=2)
