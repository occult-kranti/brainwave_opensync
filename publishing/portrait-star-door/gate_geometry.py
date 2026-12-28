"""Original Star Door kind10 aperture fit; no auth, no rendering at import."""
from dataclasses import dataclass
import math
@dataclass(frozen=True)
class Fit:
    width:int
    height:int
    available_width:float
    available_height:float
    horizon_y:float
    origin_x:float
    origin_y:float
    radius:float
    gate_left:float
    gate_right:float
    gate_top:float
    gate_bottom:float
    scale:float
    native_depth:float
    cap_fraction:float
    limiting:str

def fit(width,height,cycles,depth=.60,cap=.80,lo=.65):
    assert width>0 and height>0 and math.isfinite(cycles)
    assert 0<lo<=1 and 0<cap<=.8 and .2<=depth<=.8
    # Exact dimensions of approved native renderer, including max .051R outer bevel.
    hw=.048+.294*depth; hh=.455+.062*depth; bevel=.051
    allowed_w=.90*width; allowed_h=.90*height
    by_w=cap*allowed_w/(2*(hw+bevel))
    by_h=cap*allowed_h/(2*(hh+bevel))
    horizon=.80*height
    # A stable frame-centered x and fixed floor threshold. The permitted
    # envelope is asymmetrically vertical: reserve 20% below the threshold.
    # The cap's geometry is safe independently of aspect ratio.
    q=cycles%1
    scale=lo+(1-lo)*(.5+.5*math.cos(2*math.pi*q))
    R=min(by_w,by_h)*scale
    x=width/2; y=horizon-.386*R
    return Fit(width,height,allowed_w,allowed_h,horizon,x,y,R,
               x-(hw+bevel)*R,x+(hw+bevel)*R,
               horizon-(2*hh+bevel)*R,horizon+bevel*R,
               scale,depth,cap,'width' if by_w<by_h else 'height')

def phase_rate(measured_base_rate):
    # Bounded audible-source-derived subharmonic; no raw beat-rate brightness.
    # Derive the quicker gate's *base* first, then double the entire visual clock.
    assert measured_base_rate>0 and math.isfinite(measured_base_rate)
    nominal4x=4*measured_base_rate
    base=min(.09,nominal4x)
    return 2*base,base,base/nominal4x
