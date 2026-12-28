"""Bounded exact random-access interleaved media reconstruction, offline only.
No upload, download, credential, file, or execution-environment actions.
The caller injects an already-authorized verified-part provider and unchanged
resource gate, and pins the actual certified recipe/header/expected full SHA.
"""
from bisect import bisect_right
from hashlib import sha256
from struct import unpack_from
import re,json

BLOCK=8*1024*1024
MAX_EXTENTS=100_000
MAX_HEADER=16*1024*1024
MAX_PART=52*1024*1024

def need(ok,msg):
    if not ok: raise ValueError(msg)
def digest(b): return sha256(b).hexdigest()
def manifest_pin(m):return digest(json.dumps(m,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode())
def valid_sha(s): return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s) is not None
def check_range(offset,n,total,max_len=BLOCK):
    need(type(offset) is int and type(n) is int and 0<=offset<=total and 0<=n<=max_len and offset+n<=total,"range bound")

class IndexedSource:
    """Logical concatenation of validated parts. Provider returns complete bytes.
    Part tuple (length, sha256, opaque_key); repeated keys are allowed only with
    identical lengths and SHA. One verified part cache; no file staging.
    """
    def __init__(self, parts, provider, gate):
        self.parts=tuple(parts); self.provider=provider; self.gate=gate
        need(0<len(self.parts)<=MAX_EXTENTS,"part count")
        self.starts=[]; self.total=0; self.pins={}
        self.cached_key=None; self.cached=None
        for length,sha,key in self.parts:
            need(type(length) is int and 0<length<=MAX_PART and valid_sha(sha) and isinstance(key,str),"part descriptor")
            need(key not in self.pins or self.pins[key]==(length,sha),"inconsistent alias")
            self.pins[key]=(length,sha)
            self.starts.append(self.total);self.total+=length
    def block(self,i):
        n,h,k=self.parts[i]
        if self.cached is None or self.cached_key!=k:
            self.gate()
            self.cached=None;self.cached_key=None
            b=self.provider(k)
            need(isinstance(b,bytes) and len(b)==n and digest(b)==h,"source part digest")
            self.gate()
            self.cached=b;self.cached_key=k
        return self.cached
    def read(self,offset,n):
        check_range(offset,n,self.total)
        out=bytearray()
        while len(out)<n:
            i=bisect_right(self.starts,offset)-1
            b=self.block(i);j=offset-self.starts[i];m=min(n-len(out),len(b)-j)
            need(m>0,"part span")
            out.extend(memoryview(b)[j:j+m]);offset+=m
        return bytes(out)

def parse_co64(header,expected_header_sha,seconds,total):
    """Pinned exact header only. Mirrors the certified two co64-table ordering:
    first video offsets, second audio offsets; each pair interleaves audio then video.
    """
    need(isinstance(header,bytes) and 0<len(header)<=MAX_HEADER and digest(header)==expected_header_sha,"header digest")
    need(type(seconds) is int and 0<seconds<=MAX_EXTENTS//2 and type(total) is int and total>len(header),"count")
    tables=[]; pos=0
    for _ in range(2):
        j=header.find(b"co64",pos)
        need(j>=4 and j+12+8*seconds<=len(header),"co64 bounds")
        boxsize=unpack_from(">I",header,j-4)[0]
        need(boxsize==16+8*seconds and unpack_from(">II",header,j+4)==(0,seconds),"co64 size/count")
        arr=tuple(unpack_from(">Q",header,j+12+8*i)[0] for i in range(seconds))
        tables.append(arr);pos=j+12+8*seconds
    v,a=tables;need(a[0]==len(header),"header first extent")
    result=[]
    for i in range(seconds):
        end=a[i+1] if i+1<seconds else total
        need(a[i]<v[i]<end and v[i]-a[i]<250000 and end-v[i]<8000000,"extent order/bound")
        result.append((v[i]-a[i],end-v[i]))
    return tuple(result)

class VirtualMP4:
    def __init__(self, header, extents, audio, video, *, audio_skip, expected_total, gate):
        need(isinstance(header,bytes) and 0<len(header)<=MAX_HEADER,"header")
        self.header=header;self.audio=audio;self.video=video;self.gate=gate
        self.expected_total=expected_total
        self._verified_cache=None
        need(type(audio_skip) is int and 0<=audio_skip<audio.total,"audio skip")
        self.spans=[];self.starts=[];p=len(header);ap=audio_skip;vp=0
        need(0<len(extents)<=MAX_EXTENTS//2,"extent count")
        for an,vn in extents:
            need(type(an) is int and type(vn) is int and 0<an<250000 and 0<vn<8000000,"extent bound")
            self.starts.extend((p,p+an));self.spans.extend(((audio,ap,an),(video,vp,vn)))
            p+=an+vn;ap+=an;vp+=vn
        need(p==expected_total and ap==audio.total and vp==video.total,"source totals")
        self.total=p
    def read(self,offset,n):
        check_range(offset,n,self.total)
        out=bytearray(); steps=0
        self.gate()
        while len(out)<n:
            if steps and steps%128==0:self.gate()
            steps+=1
            if offset<len(self.header):
                k=min(n-len(out),len(self.header)-offset)
                out.extend(memoryview(self.header)[offset:offset+k]);offset+=k
            else:
                i=bisect_right(self.starts,offset)-1;src,pos,length=self.spans[i]
                d=offset-self.starts[i];k=min(n-len(out),length-d)
                need(k>0,"extent seek")
                out.extend(src.read(pos+d,k));offset+=k
        self.gate()
        return bytes(out)
    def certify(self,expected_sha):
        """Full logical replay, no physical output. Independent trusted target
        SHA must match before producing per-block checksum manifest."""
        need(valid_sha(expected_sha),"expected SHA")
        h=sha256();blocks=[]
        for off in range(0,self.total,BLOCK):
            b=self.read(off,min(BLOCK,self.total-off));h.update(b);blocks.append(digest(b))
        need(h.hexdigest()==expected_sha,"full logical digest mismatch")
        return {"total":self.total,"sha256":expected_sha,"block":BLOCK,"chunks":blocks}
    def verified_range(self,offset,n,manifest,expected_sha,expected_manifest_sha):
        check_range(offset,n,self.total)
        need(valid_sha(expected_manifest_sha) and manifest_pin(manifest)==expected_manifest_sha,"manifest digest")
        need(manifest["total"]==self.total and manifest["sha256"]==expected_sha and valid_sha(expected_sha) and manifest["block"]==BLOCK and len(manifest["chunks"])==(self.total+BLOCK-1)//BLOCK,"manifest pin")
        result=bytearray()
        while len(result)<n:
            base=(offset//BLOCK)*BLOCK;key=(expected_manifest_sha,base)
            self.gate()
            if self._verified_cache is not None and self._verified_cache[0]==key:
                b=self._verified_cache[1]
            else:
                self._verified_cache=None
                b=self.read(base,min(BLOCK,self.total-base))
                need(digest(b)==manifest["chunks"][base//BLOCK],"range block digest")
                self._verified_cache=(key,b)
            j=offset-base;k=min(n-len(result),len(b)-j)
            need(k>0,"range slice");result.extend(memoryview(b)[j:j+k]);offset+=k
        self.gate()
        return bytes(result)
