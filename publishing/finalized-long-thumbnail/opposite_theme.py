"""Future-only opposite-side search theme, preserving the canonical native cover.
No live platform action. The existing long_cover.py renderer/gate is unchanged.
"""
from dataclasses import dataclass,asdict
from pathlib import Path
import hashlib,io,json,math
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import long_cover as base

VERSION='opposite-search-theme-v1.1'
BASE_SHA='807d417106517508426564d9f960af58cc385aa354674f2fa2e9470169320ec8'
# Each row: exact owner search, truthful cover label, required independently
# attested contextual tag, whether verified actual binaural audio is required.
PHRASES=(
 ('violet','violet flame meditation music','VIOLET FLAME MEDITATION','violet-meditation',False),
 ('astral','astral healing meditation','ASTRAL MEDITATION','astral-meditation',False),
 ('spiritual','spiritual path insights','SPIRITUAL PATH','spiritual-path',False),
 ('source','connect to source meditation','CONNECT TO SOURCE','connect-to-source',False),
 ('brainwave','brainwave entrainment music','BRAINWAVE LISTENING','brainwave-listening',True),
 ('jeremiel','archangel jeremiel meditation','JEREMIEL-INSPIRED MEDITATION','jeremiel-themed',False),
 ('arcturian','arcturian healing chamber','ARCTURIAN CHAMBER-INSPIRED','arcturian-themed',False),
 ('astrology','beyond meditation and ling astrology',None,None,False),
 ('guided','lead meditation session',None,None,False),
 ('tunnel','relaxing tunnel sensory visual therapy','RELAXING TUNNEL VISUALS','native-tunnel',False),
 ('biodecoding','biodecoding meditation',None,None,False),
 ('spiral','spiral focus meditation','SPIRAL FOCUS MEDITATION','native-spiral',False),
)
KEYS={p[0]:p for p in PHRASES}
ELIGIBLE={p[3] for p in PHRASES if p[3]}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
@dataclass(frozen=True)
class Context:
    # These are independent publisher metadata, not worker labels or guessed
    # meanings from frequency. The proof reference is kept in private receipts.
    tags:tuple[str,...]
    native_audio_mode:str
    native_audio_verified:bool
    proof_reference:str
    verified_last_public_key:str|None
    verified_empty_history:bool=False
    def validate(self):
        require(isinstance(self.tags,tuple) and len(set(self.tags))==len(self.tags) and all(x in ELIGIBLE for x in self.tags),'unrecognized contextual evidence')
        require(type(self.native_audio_verified) is bool and type(self.verified_empty_history) is bool,'explicit independent verification flags required')
        require(isinstance(self.proof_reference,str) and bool(self.proof_reference.strip()),'independent content proof reference required')
        require(isinstance(self.native_audio_mode,str) and bool(self.native_audio_mode.strip()),'actual audio mode required')
        if self.verified_last_public_key is None:require(self.verified_empty_history,'actual last-Public phrase observation required')
        else:require(not self.verified_empty_history and self.verified_last_public_key in KEYS and KEYS[self.verified_last_public_key][2] is not None,'invalid actual last-Public phrase')
def select_theme(ctx):
    ctx.validate()
    start=0 if ctx.verified_last_public_key is None else next(i+1 for i,p in enumerate(PHRASES) if p[0]==ctx.verified_last_public_key)
    for step in range(len(PHRASES)):
        key,search,label,tag,binaural=PHRASES[(start+step)%len(PHRASES)]
        if key==ctx.verified_last_public_key or label is None or tag not in ctx.tags:continue
        if binaural and not (ctx.native_audio_verified and ctx.native_audio_mode.casefold()=='binaural'):continue
        return {'key':key,'search':search,'label':label}
    raise ValueError('HOLD: no distinct independently relevant opposite-side theme')
def png(im):
    out=io.BytesIO();im.save(out,format='PNG',optimize=True);return out.getvalue()
def image_from_bytes(b):
    im=Image.open(io.BytesIO(b));im.load();return im.convert('RGB')
def _lum(rgb):
    z=np.asarray(rgb,dtype=np.float32)/255
    return np.where(z<=.04045,z/12.92,((z+.055)/1.055)**2.4)@np.array([.2126,.7152,.0722],dtype=np.float32)
def _box_rect(b,W,H):
    return max(0,b[0]-6),max(0,b[1]-6),min(W,b[2]+6),min(H,b[3]+6)
def _overlap(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
def place_theme(im,spec,selection,font_dir,layout):
    """Choose only an actually dark and quiet opposite-side space.
    No veil, panel or clipping of geometric art; fail closed if none fits.
    """
    require(im.mode=='RGB' and im.size==(1280,720),'exact canonical landscape base required')
    bold,_=base.fonts(font_dir)
    W,H=im.size;d=ImageDraw.Draw(im);rgb=np.asarray(im,dtype=np.uint8)
    opposite='RIGHT' if spec.side=='LEFT' else 'LEFT'
    lo,hi=(680,1254) if opposite=='RIGHT' else (24,590)
    mid=(lo+hi)//2
    color='#F4FAFF';fg=_lum([244,250,255])
    # Try bounded edge bands only, never the art's center. A dark, flat
    # local patch need not exactly match the main typography substrate.
    # Keep the original center first; move slightly toward the outer edge.
    centers=tuple(dict.fromkeys([mid,mid+(24 if opposite=='RIGHT' else -24),mid+(-24 if opposite=='RIGHT' else 24),mid+(48 if opposite=='RIGHT' else -48)]))
    for font_px in range(48,35,-1):
        font=ImageFont.truetype(str(bold),font_px)
        if d.textlength(selection['label'],font=font)>hi-lo-12:continue
        for center,y in ((x,y) for y in (49,88,125,165,670,635) for x in centers):
            box=list(d.textbbox((center,y),selection['label'],font=font,anchor='mm',stroke_width=1))
            if not (lo<=box[0]<box[2]<=hi and 24<=box[1]<box[3]<=696):continue
            mobile=[box[0]//4,box[1]//4,(box[2]+3)//4,(box[3]+3)//4]
            if mobile[3]-mobile[1]<9:continue
            roi=_box_rect(box,W,H)
            if any(_overlap(roi,row['bounds']) for row in layout):continue
            patch=rgb[roi[1]:roi[3],roi[0]:roi[2]]
            if not patch.size:continue
            # Near-uniform dark local colors are valid negative space even
            # if the art background uses a different shade than the backdrop.
            # Use robust median RGB; additionally require absolute darkness
            # and reject even sparse bright contours.
            median=np.median(patch.reshape(-1,3),axis=0)
            delta=np.abs(patch.astype(np.int16)-median).max(axis=2)
            clear=float((delta<=14).mean())
            lum=_lum(patch)
            dark95=float(np.percentile(lum,95));dark99=float(np.percentile(lum,99))
            contrast=float(np.percentile((fg+.05)/(lum+.05),5))
            # Reject art contours/bright details even if the rest is dark.
            edge=max(float(np.percentile(np.abs(np.diff(lum,axis=0)),95)),
                     float(np.percentile(np.abs(np.diff(lum,axis=1)),95)))
            quiet=clear>=.90 or (clear>=.85 and dark95<=.008 and dark99<=.020 and edge<=.008)
            if not quiet or dark95>.025 or dark99>.06 or contrast<4.5 or edge>.035:continue
            out=im.copy();pen=ImageDraw.Draw(out)
            pen.text((center,y),selection['label'],font=font,anchor='mm',fill=color,stroke_width=1,stroke_fill=spec.background)
            a=np.asarray(out);outside=np.ones((H,W),dtype=bool);outside[roi[1]:roi[3],roi[0]:roi[2]]=False
            require(np.array_equal(a[outside],rgb[outside]),'unexpected pixels outside text footprint')
            return out,{'role':'opposite-theme','side':opposite,'text':selection['label'],'font_px':font_px,'bounds':box,
                        'mobile_bounds':mobile,'contrast_p5':contrast,'quiet_background_fraction':clear,'local_median_rgb':median.tolist(),'darkness_p95':dark95,'darkness_p99':dark99,'edge_p95':edge,'exclusive_roi':list(roi)}
    raise ValueError('HOLD: no visually quiet, legible opposite-side space')
def render(frame,spec,font_dir,ctx):
    require(base.file_sha(base.__file__)==BASE_SHA,'legacy renderer source pin mismatch')
    selection=select_theme(ctx)
    large,small,receipt=base.render(frame,spec,font_dir)
    require(sha(large)==receipt['cover_sha256'] and sha(small)==receipt['preview_sha256'],'canonical base proof mismatch')
    original=image_from_bytes(large)
    out,row=place_theme(original,spec,selection,font_dir,receipt['layout'])
    # PNG preserves exact decoded canonical-base pixels outside overlay;
    # no JPEG re-encoding of the existing art. Strict size budget maintained.
    final=png(out);mobile=png(out.resize((320,180),Image.Resampling.LANCZOS))
    require(len(final)<2_000_000,'opposite-theme PNG exceeds thumbnail byte budget; HOLD')
    require(np.array_equal(np.asarray(image_from_bytes(final)),np.asarray(out)),'lossless output mismatch')
    evidence={'version':VERSION,'renderer_sha256':base.file_sha(__file__),'base_renderer_sha256':BASE_SHA,
              'base_receipt':receipt,'theme_context':asdict(ctx),'theme':selection,'opposite_layout':row,
              'cover_sha256':sha(final),'preview_sha256':sha(mobile),'media_format':'PNG','no_title_change':True}
    return final,mobile,evidence
def release_gate(master,frame,expected,font_dir,cover,mobile,receipt,actual_expected_side,approved_renderer_sha,expected_slot,ctx):
    require(base.file_sha(__file__)==approved_renderer_sha,'unapproved opposite-theme renderer')
    require(expected.side==actual_expected_side and expected.schedule_slot==expected_slot,'stale side or release slot')
    frame_bytes=Path(frame).read_bytes()
    proof=base.certify_master_frame(master,frame_bytes,expected)
    final,preview,r=render(frame_bytes,expected,font_dir,ctx)
    require(Path(cover).read_bytes()==final and Path(mobile).read_bytes()==preview,'opposite cover or mobile bytes differ; HOLD')
    require(json.loads(Path(receipt).read_text())==json.loads(json.dumps(r)),'opposite-theme receipt differs; HOLD')
    return {'status':'PASS','template':VERSION,'provenance':proof,'edition':expected.edition_id,'slot':expected_slot,
            'cover':r['cover_sha256'],'preview':r['preview_sha256'],'selected_theme':r['theme']['key']}
