"""Canonical OpenSync long-form cover renderer and pre-publish gate.
The verified runtime frame, release metadata and expected side must be supplied
by the publisher from independent source QA / scheduling inventory, not a worker's receipt.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import hashlib, io, json, re, os, stat
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

VERSION="long-cover-final-a-v1.3-mandelbrot-fullbleed"
FONT_HASHES={"Inter_700Bold.ttf":"fbe825cbfc749317f57a1433d3905aa9d3f388732fd29b8e8a36f34845e3bc3e",
             "Inter_400Regular.ttf":"a414b48aa577ef2c62ebb135341ddeef33ee26a4f5dc9f787f93c1aab08ebb50"}
THEMES={"BRAIN RESET":("BRAIN","RESET"), "CHAKRA TUNING":("CHAKRA","TUNING"), "HEALING FREQUENCY":("HEALING","FREQUENCY")}
FAMILIES={"ASCEND":"PORTAL","HOLLOW COIL":"PORTAL","STAR DOOR":"PORTAL","SAND":"SAND","MANDELBROT":"FRACTAL","MODELED CYMATICS":"MODELED CYMATICS"}
HEX=re.compile(r"^#[0-9a-fA-F]{6}$")
HZ=re.compile(r"^[0-9]+(?:\.[0-9]+)?(?:[–→/][0-9]+(?:\.[0-9]+)?)* Hz$")
DURATION=re.compile(r"^(?:\d{1,2}:)?\d{1,2}:\d{2}$")
SHA=re.compile(r"^[0-9a-f]{64}$")
def contrast(a,b):
    def lum(x):
        v=[int(x[i:i+2],16)/255 for i in (1,3,5)]
        l=[z/12.92 if z<=.04045 else ((z+.055)/1.055)**2.4 for z in v]
        return sum(x*y for x,y in zip(l,(.2126,.7152,.0722)))
    a,b=sorted((lum(a),lum(b)));return (b+.05)/(a+.05)
def hash_bytes(b): return hashlib.sha256(b).hexdigest()
def file_sha(p): return hash_bytes(Path(p).read_bytes())
def require(ok,msg):
    if not ok: raise ValueError(msg)
@dataclass(frozen=True)
class Spec:
    hz:str; preset:str; theme:str; duration:str; family:str; details:str
    side:str; accent:str; secondary:str; background:str
    source_sha256:str
    source_video_sha256:str
    source_timestamp_seconds:float
    layer_families:tuple[str,...]=()
    edition_id:str=""
    schedule_slot:str=""
    # Publisher supplies this tuple only after verifying creator-side ad settings.
    # No assertion about platform-served advertising. No evidence means no badge.
    creator_no_ads_for:tuple[str,str,str]|None=None
    def validate(self):
        if self.creator_no_ads_for is not None:
            require(self.creator_no_ads_for==(self.edition_id,self.source_video_sha256,self.schedule_slot),
                    "creator ad confirmation must match edition, master and slot")
        require(bool(self.edition_id.strip()) and bool(self.schedule_slot.strip()),"independently selected edition and release slot required")
        require(HZ.fullmatch(self.hz),"invalid explicit frequency")
        require(self.theme in THEMES,"stale or invalid hook, including STOP SCROLLING")
        require(DURATION.fullmatch(self.duration),"invalid exact duration")
        fields=list(map(int,self.duration.split(":"))); require(fields[-1]<60 and (len(fields)==2 or fields[-2]<60), "invalid displayed clock")
        require(sum(v*60**i for i,v in enumerate(reversed(fields)))>=180,"long cover only")
        require(self.family in FAMILIES,"retired/unknown visual family")
        require(self.side in ("LEFT","RIGHT"),"invalid side")
        require(all(x in FAMILIES for x in self.layer_families),"retired/unknown secondary layer; Blue Drift forbidden")
        require(len(self.layer_families)<=2,"too many layers")
        require(1<=len(self.preset)<=50 and 1<=len(self.details)<=90,"missing/oversize preset or audio details")
        for text in (self.preset,self.details):
            require(not re.search(r"STOP\s*SCROLLING|BLUE\s*(DRIFT|VEIL)|NO\s*ADS",text,re.I),"forbidden legacy label")
        require(all(HEX.fullmatch(x) for x in (self.accent,self.secondary,self.background)),"invalid palette")
        require(contrast(self.accent,self.background)>=4.5 and contrast(self.secondary,self.background)>=4.5 and contrast("#F4FAFF",self.background)>=4.5,"insufficient thumbnail text contrast")
        require(SHA.fullmatch(self.source_sha256) and SHA.fullmatch(self.source_video_sha256),"missing source hashes")
        require(2<=self.source_timestamp_seconds<=60,"choose actual native frame after/at 2s")
def smooth(z):
    z=np.clip(z,0,1);return z*z*(3-2*z)
def fonts(font_dir):
    d=Path(font_dir)
    for n,sha in FONT_HASHES.items():
        require(file_sha(d/n)==sha,"font byte mismatch: "+n)
    return d/"Inter_700Bold.ttf", d/"Inter_400Regular.ttf"
def jpeg(im):
    b=io.BytesIO();im.save(b,format="JPEG",quality=95,subsampling=0,optimize=True);return b.getvalue()
def render(frame, spec:Spec, font_dir):
    spec.validate(); B,R=fonts(font_dir); data=frame if isinstance(frame,bytes) else Path(frame).read_bytes()
    require(hash_bytes(data)==spec.source_sha256,"actual source-frame hash mismatch")
    raw=Image.open(io.BytesIO(data)).convert("RGB")
    require(abs(raw.width/raw.height-16/9)<0.015,"source image must be native landscape")
    raw=raw.resize((1280,720),Image.Resampling.LANCZOS)
    # Smooth art crop, not a giant panel or a hard divider. Preserve native pixels
    # at focal region. Input must be a clean frame from the exact selected master.
    canvas=Image.new("RGB",(1280,720),spec.background)
    xx=np.arange(1000,dtype=np.float32)
    if spec.family=="MANDELBROT":
        # Owner-approved 2026-12-31: full native 16:9 fractal, no crop, fade,
        # dark side panel or opaque badge. Only glyphs overlay the image.
        canvas=raw.copy()
        x=312 if spec.side=="LEFT" else 953
    elif spec.family in ("SAND","MODELED CYMATICS"):
        # Centered native circular plate must not be cut by the portal fade.
        # Preserve the whole circular plate using a square, aspect-preserving
        # crop, then blend only the surrounding 20px perimeter, outside the plate.
        crop=raw.crop((280,0,1000,720)).resize((630,630),Image.Resampling.LANCZOS)
        gy,gx=np.ogrid[:630,:630]
        edge=np.minimum(np.minimum(gx,629-gx),np.minimum(gy,629-gy))
        mask_array=(smooth(edge/20)*255).astype("uint8")
        # The native centered plate, 0.89 of square height at most, fits
        # into the fully opaque 590px inner zone. No painting over its ring.
        require(np.all(mask_array[20:610,20:610]==255),"sand plate safe zone faded")
        offset=(635,45) if spec.side=="LEFT" else (15,45)
        x=312 if spec.side=="LEFT" else 953
        canvas.paste(crop,offset,Image.fromarray(mask_array))
    else:
        if spec.side=="LEFT":
            crop=raw.crop((0,0,1000,720));q=smooth((xx-155)/280);offset=(280,0);x=312
        else:
            crop=raw.crop((280,0,1280,720));q=(1-smooth((xx-540)/215))*smooth((xx-216)/100);offset=(0,0);x=953
        mask=Image.fromarray(np.broadcast_to((q*255).astype("uint8"),(720,1000)).copy())
        canvas.paste(crop,offset,mask)
    d=ImageDraw.Draw(canvas); layout=[]; ivory="#F4FAFF";gold="#F4D9A2";muted="#C9DDE9"
    def t(role,txt,y,n,max_width,col,bold=True,stroke=1,min_size=20):
        f=ImageFont.truetype(str(B if bold else R),n)
        while d.textlength(txt,font=f)>max_width and n>min_size:
            n-=1;f=ImageFont.truetype(str(B if bold else R),n)
        require(d.textlength(txt,font=f)<=max_width,role+" cannot fit")
        if spec.family=="MANDELBROT":
            stroke=max(stroke, 4 if n>=55 else 3)
        box=d.textbbox((x,y),txt,font=f,anchor="mm",stroke_width=stroke)
        require((24<=box[0]<box[2]<=590 if spec.side=="LEFT" else 680<=box[0]<box[2]<=1254) and 24<=box[1]<box[3]<=655,role+" outside safe zone")
        d.text((x,y),txt,font=f,anchor="mm",fill=col,stroke_width=stroke,stroke_fill=spec.background)
        layout.append({"role":role,"text":txt,"font_px":n,"bounds":list(box)})
    badge=spec.creator_no_ads_for is not None
    if spec.family=="MANDELBROT":
        t("frequency",spec.hz,137,105,535,spec.accent,stroke=4,min_size=58)
        t("preset",spec.preset.upper(),211,35,535,ivory,min_size=24)
        t("hook",spec.theme,292,70,535,ivory,min_size=46)
        t("duration",spec.duration,385,74,535,gold,min_size=50)
        t("sync","FREQUENCY-SYNCED FRACTAL",466,31,535,spec.accent,min_size=23)
        t("details",spec.details.upper(),519,25,535,muted,False,min_size=18)
    else:
        t("frequency",spec.hz,108,126,540,spec.accent,stroke=2,min_size=64)
        t("preset",spec.preset.upper(),191,39,535,ivory,min_size=26)
        hook=THEMES[spec.theme]
        t("hook1",hook[0],270,94,535,ivory,min_size=63)
        t("hook2",hook[1],348,88,535,spec.secondary,min_size=63)
        d.rounded_rectangle((x-178,420,x+178,504),radius=15,fill="#182B3A",outline=spec.accent,width=2)
        t("duration",spec.duration,462,72,340,gold,min_size=50)
        d.rounded_rectangle((x-260,534,x+260,586),radius=13,fill="#142E32",outline=spec.accent,width=3)
        t("sync","MODELED CYMATICS" if spec.family=="MODELED CYMATICS" else "FREQUENCY-SYNCED "+FAMILIES[spec.family],560,33,482,spec.accent,min_size=26)
        badge=spec.creator_no_ads_for is not None
        t("details",spec.details.upper(),609 if badge else 625,24,535,muted,False,min_size=18)
    if badge and spec.family=="MANDELBROT":
        t("creator_ads","NO ADS ADDED",580,38,535,gold,min_size=28)
    elif badge:
        # Avoid the lower-right player clock and leave the artwork untouched.
        cx=x if spec.side=="LEFT" else x-55
        rect=(cx-181,634,cx+181,692)
        require(layout[-1]["bounds"][3]+6<rect[1],"details collide with badge")
        fg,bg,rim="#FFFFFF","#071421","#FFD588"
        require(contrast(fg,bg)>=12 and contrast(rim,bg)>=7,"badge contrast")
        glow=Image.new("L",canvas.size)
        ImageDraw.Draw(glow).rounded_rectangle(rect,14,outline=176,width=6)
        canvas.paste(rim,(0,0,*canvas.size),glow.filter(ImageFilter.GaussianBlur(6)))
        d.rounded_rectangle(rect,14,fill=bg,outline=rim,width=3)
        label="NO ADS ADDED"
        font=ImageFont.truetype(str(B),40)
        pos=(cx,662)
        box=d.textbbox(pos,label,font=font,anchor="mm")
        require(rect[0]+10<=box[0] and box[2]<=rect[2]-10 and
                rect[1]+6<=box[1] and box[3]<=rect[3]-6,"badge text overflow")
        d.text(pos,label,font=font,anchor="mm",fill=fg)
        layout.append(dict(role="creator_ads",text=label,font_px=40,bounds=list(box),
                           border=list(rect),glow_radius=6,contrast=round(contrast(fg,bg),2)))
    for a,b in zip(layout,layout[1:]):
        require(a["bounds"][3]<b["bounds"][1],"text regions overlap")
    large=jpeg(canvas);preview=jpeg(canvas.resize((320,180),Image.Resampling.LANCZOS))
    require(len(large)<2_000_000,"thumbnail exceeds byte budget")
    receipt=dict(version=VERSION,renderer_sha256=file_sha(__file__),font_sha256=FONT_HASHES,
                 spec=asdict(spec),cover_sha256=hash_bytes(large),preview_sha256=hash_bytes(preview),layout=layout)
    return large,preview,receipt
def write(frame,spec,font_dir,output):
    large,preview,receipt=render(frame,spec,font_dir)
    p=Path(output);p.write_bytes(large);p.with_suffix(".mobile.jpg").write_bytes(preview)
    p.with_suffix(".receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True))
    return receipt
def verify(frame,expected:Spec,font_dir,cover,mobile,receipt,actual_expected_side):
    # Do not trust worker-reported metadata. Re-render with independently selected
    # release metadata, verified frame SHA, native master SHA and actual scheduling side.
    require(expected.side==actual_expected_side,"side does not match release sequence")
    large,small,r=render(frame,expected,font_dir)
    require(Path(cover).read_bytes()==large,"cover differs from canonical renderer; HOLD")
    require(Path(mobile).read_bytes()==small,"mobile preview not canonical; HOLD")
    actual=json.loads(Path(receipt).read_text())
    require(actual==json.loads(json.dumps(r)),"receipt stale, forged, or wrong policy; HOLD")
    return {"status":"PASS","template":VERSION,"cover":r["cover_sha256"],"preview":r["preview_sha256"]}

def certify_master_frame(master, frame, expected:Spec):
    """Hash and decode on the same non-symlink file descriptor."""
    import subprocess, fractions
    frame_bytes=frame if isinstance(frame,bytes) else Path(frame).read_bytes()
    fd=os.open(master,os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        require(stat.S_ISREG(before.st_mode),"verified physical master required")
        with os.fdopen(os.dup(fd),"rb") as f:
            require(hashlib.file_digest(f,"sha256").hexdigest()==expected.source_video_sha256,"master hash mismatch")
        # ffprobe and ffmpeg open the same inode through the passed descriptor.
        path=f"/proc/self/fd/{fd}"
        j=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,avg_frame_rate,r_frame_rate,duration,nb_frames","-of","json",path],timeout=30,pass_fds=(fd,)))
        v=j["streams"][0];fps=fractions.Fraction(v["avg_frame_rate"])
        require(fps==24 and fractions.Fraction(v["r_frame_rate"])==24 and (v["width"],v["height"])==(1920,1080),"expected 1080p24 certified master")
        target=sum(int(v)*60**i for i,v in enumerate(reversed(expected.duration.split(":"))))
        actual=fractions.Fraction(v["duration"]);require(0<=target-actual<=1.05,"native master duration disagrees with display duration")
        n=fractions.Fraction(str(expected.source_timestamp_seconds))*fps
        require(n.denominator==1,"timestamp must be exact frame")
        proc=subprocess.run(["ffmpeg","-v","info","-i",path,"-vf",f"select=eq(n\\,{int(n)}),showinfo","-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=90,pass_fds=(fd,),check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        raw=proc.stdout
        times=re.findall(r"\bpts_time:([0-9.]+)",proc.stderr.decode(errors="replace"))
        require(len(times)==1 and abs(float(times[0])-expected.source_timestamp_seconds)<1e-4,"selected output frame PTS mismatch")
        after=os.fstat(fd)
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),"master changed while checking")
    finally: os.close(fd)
    require(len(raw)==v["width"]*v["height"]*3,"missing decoded master frame")
    im=Image.open(io.BytesIO(frame_bytes)).convert("RGB")
    require(im.size==(v["width"],v["height"]) and im.tobytes()==raw,"source pixels not exact master frame; HOLD")
    require(hash_bytes(frame_bytes)==expected.source_sha256,"source file hash mismatch")
    return {"video_sha256":expected.source_video_sha256,"source_frame":int(n),"pts_seconds":float(times[0]),"raw_rgb_sha256":hash_bytes(raw)}
def release_gate(master,frame,expected,font_dir,cover,mobile,receipt,actual_expected_side,approved_renderer_sha,expected_slot):
    require(file_sha(__file__)==approved_renderer_sha,"renderer not pinned by independent release policy")
    require(expected.schedule_slot==expected_slot,"stale or different release slot")
    frame_bytes=Path(frame).read_bytes()
    proof=certify_master_frame(master,frame_bytes,expected)
    result=verify(frame_bytes,expected,font_dir,cover,mobile,receipt,actual_expected_side)
    return dict(result,provenance=proof,edition=expected.edition_id,slot=expected_slot,renderer_sha256=approved_renderer_sha)

