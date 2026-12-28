"""Artistic chakra-inspired two-color palettes and soft stationary backdrop.
Opt-in only; does not change native modal geometry, grain positions, density,
weights, optical kernel, feeder, or playback. Not a physical/medical claim.
"""
from dataclasses import dataclass
import colorsys, hashlib, math
import numpy as np
from scipy.ndimage import zoom, gaussian_filter

ART_PALETTES={
    'root':((1.,.29,.25),(.31,.92,.87)),
    'sacral':((1.,.67,.35),(.62,.87,.99)),
    'solar plexus':((1.,.81,.32),(.60,.49,1.)),
    'heart':((.40,.95,.58),(1.,.52,.75)),
    'throat':((.31,.80,1.),(1.,.66,.33)),
    'third eye':((.61,.55,1.),(1.,.78,.36)),
    'crown':((.72,.49,1.),(1.,.88,.60)),
}
# Common artistic palette conventions; this mapping does NOT establish
# that any carrier biologically corresponds to a chakra.
FREQUENCY_ART_KEYS={396:'root',417:'sacral',528:'solar plexus',639:'heart',741:'throat',852:'third eye',963:'crown'}

@dataclass(frozen=True)
class Palette:
    rgb_primary: tuple
    rgb_contrast: tuple
    caption: str
    carriers: tuple
    @property
    def sand_colors(self):return np.asarray([self.rgb_primary,self.rgb_contrast],dtype='f4')

def palette_for(left_hz,right_hz,*,chakra=None):
    ls,rs=float(left_hz),float(right_hz)
    if not (math.isfinite(ls) and math.isfinite(rs) and ls>0 and rs>0):
        raise ValueError('verified positive source carriers required')
    k=chakra.strip().lower() if chakra else None
    if k is not None and k not in ART_PALETTES:raise ValueError('unrecognized artistic chakra tag')
    # When user provides a verified chakra tag, use it. Otherwise map an
    # exact nominal common carrier to the artistic palette, without imposing
    # a chakra label on an unrelated preset.
    if k is None:k=FREQUENCY_ART_KEYS.get(ls,FREQUENCY_ART_KEYS.get(rs))
    if k is not None:
        a,b=ART_PALETTES[k]
        return Palette(a,b,f'{k} inspired artwork',(ls,rs))
    # Unclassified presets: deterministic chromatic contrast from the log
    # carrier ratio, not medical interpretation or approximate audio.
    mean=(ls+rs)*.5
    hue=(math.log2(mean/440.)*.48+.17)%1.
    a=colorsys.hsv_to_rgb(hue,.64,1.)
    b=colorsys.hsv_to_rgb((hue+.49)%1.,.53,.96)
    return Palette(tuple(a),tuple(b),'frequency-derived art palette',(ls,rs))

def _cloud_texture(height,width,seed):
    """One precomputed, seamless broad cloud field; no angular motion."""
    if min(height,width)<32:raise ValueError('image too small')
    # Render at a bounded low resolution and upsample once. Low frequencies
    # only, no sharp features or competing decorative details.
    rows=112;cols=max(32,round(rows*width/height))
    rng=np.random.default_rng(seed)
    clouds=np.zeros((rows,cols),dtype=np.float32)
    for gy,gx,w in [(5,max(4,round(5*width/height)),.55),(10,max(4,round(10*width/height)),.30),(21,max(4,round(21*width/height)),.15)]:
        coarse=rng.random((gy,gx),dtype=np.float32)
        layer=zoom(coarse,(rows/gy,cols/gx),order=3,mode='reflect',prefilter=True)[:rows,:cols]
        assert layer.shape==(rows,cols)
        clouds+=w*np.clip(layer,0,1)
    clouds=gaussian_filter(clouds,.75)
    lo,hi=float(clouds.min()),float(clouds.max())
    clouds=np.clip((clouds-lo)/max(1e-6,hi-lo),0,1)**1.20
    clouds=zoom(clouds,(height/rows,width/cols),order=1,mode='nearest',prefilter=False)[:height,:width]
    return np.clip(clouds,0,1).astype('f4')

def prepare_ambient(height,width,palette,*,center=None,plate_radius=None):
    """Precompute stationary atmosphere around the exact existing plate center."""
    cx,cy=(width/2,height/2) if center is None else map(float,center)
    R=min(height,width)*.43 if plate_radius is None else float(plate_radius)
    if R<=0 or not (0<=cx<=width and 0<=cy<=height):raise ValueError('invalid plate geometry')
    seed=int.from_bytes(hashlib.sha256(repr(palette.carriers).encode()).digest()[:8],'big')
    cloud=_cloud_texture(height,width,seed)
    yy,xx=np.ogrid[:height,:width]
    r=np.hypot((xx+.5-cx)/R,(yy+.5-cy)/R).astype('f4')
    # Broad centered wash, with the cloud texture fading continuously
    # -- no marker, hard outline, ring, or new sharp pattern.
    envelope=np.exp(-.32*r*r)
    field=envelope*(.24+.76*cloud)
    return np.clip(field,0,1).astype('f4')

def ambient_delta(field,palette,source_frame,cadence,*,strength=.30,long_mix=None):
    """Optical RGB background delta only, maximum 30% strength.
    Optional long_mix [0,1] follows the caller's existing reciprocal color clock;
    for Shorts omit it for fixed two-color selection. Integer sample-clock pulse
    is very subtle (±5%) and no angular movement occurs.
    """
    if not (0<=strength<=.30):raise ValueError('ambient glow stays at most 30%')
    f=int(source_frame)%cadence.period_frames
    samples=f*cadence.sample_step
    phase=2*np.pi*(samples%(cadence.leg_s*cadence.sample_rate))/(cadence.leg_s*cadence.sample_rate)
    pulse=.95+.05*math.cos(phase)
    a,b=palette.sand_colors
    mix=0.20 if long_mix is None else float(long_mix)
    if not 0<=mix<=1:raise ValueError('invalid reciprocal color mix')
    rgb=a*(1-mix)+b*mix
    return (np.asarray(field,dtype='f4')[...,None]*(strength*.65*pulse)*rgb).astype('f4')

def under_plate_fill(native_fill,ambient_crop,edge,*,inner_fraction=.30):
    """Add low-frequency ambient light UNDER existing grains. Outside edge
    contribution is exactly the canvas delta; within plate it is only a
    30% shade, avoiding hard seams and preserving contrast. Pass the exact
    background delta crop resampled to native plate grid.
    """
    n=np.asarray(native_fill,dtype='f4');a=np.asarray(ambient_crop,dtype='f4');e=np.asarray(edge,dtype='f4')
    if n.shape!=a.shape or n.shape!=e.shape+(3,):raise ValueError('plate/crop shape mismatch')
    if not 0<=inner_fraction<=.30 or not np.all((e>=0)&(e<=1)):raise ValueError('unbounded plate fill')
    return np.clip(n+a*((1-e)+inner_fraction*e)[...,None],0,1)

def neutral_canvas(height,width,field):
    """Near-black neutral substrate for new opt-in background treatment.
    Replaces only the old violet canvas wash; retain native plate sheen,
    grain optics and all geometry. Use ambient_delta as its tinted light.
    """
    a=np.asarray(field,dtype='f4')
    if a.shape!=(height,width):raise ValueError('canvas/field shape mismatch')
    dark=np.array([.014,.017,.027],dtype='f4')
    return np.clip(dark+a[...,None]*np.array([.009,.010,.014],dtype='f4'),0,1)
