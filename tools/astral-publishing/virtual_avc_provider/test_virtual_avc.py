import unittest, struct, random
from unittest.mock import patch
import virtual_avc
from virtual_avc import *
class Tests(unittest.TestCase):
    def fixture(self):
        # Two audio units, two video units; header with valid co64 arrays.
        a1,a2=b"abc",b"defgh"; v1,v2=b"V"*9,b"W"*7
        n=2; hb=16+n*8; start=2*hb
        aoff=[start,start+len(a1)+len(v1)];voff=[aoff[0]+len(a1),aoff[1]+len(a2)]
        def table(offs):return struct.pack(">I4sII",hb,b"co64",0,n)+b"".join(struct.pack(">Q",o) for o in offs)
        header=table(voff)+table(aoff)
        full=header+a1+v1+a2+v2
        # source audio includes a skipped container header; source boundaries
        # do not align with output interleave and range boundaries.
        ad={"a0":b"HH"+a1[:1],"a1":a1[1:]+a2}
        vd={"v0":v1[:4],"v1":v1[4:]+v2}
        def src(d):return IndexedSource([(len(b),digest(b),k) for k,b in d.items()],d.__getitem__,lambda:None)
        ex=parse_co64(header,digest(header),n,len(full))
        model=VirtualMP4(header,ex,src(ad),src(vd),audio_skip=2,expected_total=len(full),gate=lambda:None)
        return model,full,header
    def test_exact_and_random(self):
        m,f,_=self.fixture();self.assertEqual(m.read(0,len(f)),f);p=m.certify(digest(f))
        r=random.Random(66)
        for _ in range(500):
            start=r.randrange(len(f));n=r.randrange(1,len(f)-start+1)
            self.assertEqual(m.verified_range(start,n,p,digest(f),manifest_pin(p)),f[start:start+n])
    def test_partial_unaligned(self):
        m,f,_=self.fixture();p=m.certify(digest(f))
        self.assertEqual(m.verified_range(65,8,p,digest(f),manifest_pin(p)),f[65:73])
    def test_manifest_mutation(self):
        m,f,_=self.fixture();p=m.certify(digest(f));pin=manifest_pin(p);p["chunks"][0]="0"*64
        with self.assertRaisesRegex(ValueError,"manifest digest"):m.verified_range(5,3,p,digest(f),pin)
        with self.assertRaisesRegex(ValueError,"block digest"):m.verified_range(5,3,p,digest(f),manifest_pin(p))
        with self.assertRaisesRegex(ValueError,"full logical"):m.certify("0"*64)
    def test_source_mutation(self):
        x=IndexedSource([(3,digest(b"abc"),"a")],lambda _:b"abd",lambda:None)
        with self.assertRaisesRegex(ValueError,"part digest"):x.read(0,3)
    def test_alternate_alias_and_bad_totals(self):
        with self.assertRaisesRegex(ValueError,"inconsistent alias"):
            IndexedSource([(3,digest(b"abc"),"a"),(3,digest(b"abd"),"a")],lambda _:b"abc",lambda:None)
        m,f,h=self.fixture()
        with self.assertRaisesRegex(ValueError,"source totals"):
            VirtualMP4(h,[(3,9)],m.audio,m.video,audio_skip=2,expected_total=len(f),gate=lambda:None)
    def test_pinned_header_bad(self):
        m,f,h=self.fixture()
        with self.assertRaisesRegex(ValueError,"header digest"):parse_co64(h,"0"*64,2,len(f))
        with self.assertRaisesRegex(ValueError,"size/count"):parse_co64(h,digest(h),1,len(f))
    def test_cross_block_and_unaligned_resume(self):
        m,f,_=self.fixture()
        with patch.object(virtual_avc,'BLOCK',16):
            p=m.certify(digest(f));pin=manifest_pin(p)
            self.assertGreater(len(p['chunks']),1)
            self.assertEqual(m.verified_range(11,43,p,digest(f),pin),f[11:54])
            self.assertEqual(m.verified_range(31,17,p,digest(f),pin),f[31:48])
    def test_verified_block_cache_and_gate(self):
        m,f,_=self.fixture()
        with patch.object(virtual_avc,'BLOCK',16):
            p=m.certify(digest(f)); pin=manifest_pin(p)
            with patch.object(m,'read',wraps=m.read) as read:
                self.assertEqual(m.verified_range(11,10,p,digest(f),pin),f[11:21])
                self.assertEqual(m.verified_range(21,10,p,digest(f),pin),f[21:31])
                self.assertEqual(read.call_count,2)
            m.gate=lambda:(_ for _ in ()).throw(ValueError('hold'))
            with self.assertRaisesRegex(ValueError,'hold'):m.verified_range(21,10,p,digest(f),pin)
    def test_range_bounds(self):
        m,f,_=self.fixture()
        for s,n in [(-1,1),(len(f),1),(0,BLOCK+1)]:
            with self.assertRaisesRegex(ValueError,"range bound"):m.read(s,n)
unittest.main(verbosity=2)
