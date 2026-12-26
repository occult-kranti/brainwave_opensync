"""Deterministic duration-aware, breathing-synchronized color clock (no geometry edits)."""
import math

def color_count(display_seconds:int)->int:
    if display_seconds<=0: raise ValueError('duration must be positive')
    return 2 if display_seconds<=1342 else 3 if display_seconds<=12813 else 4 if display_seconds<=25627 else 5 if display_seconds<=32949 else 6

def breathing_warp(t:float,period:float=6.,strength:float=.25)->float:
    # Monotonic: derivative 1+strength*cos(w*t) stays in [0.75,1.25].
    assert 0<=strength<1 and period>0
    w=2*math.pi/period
    return t+strength*math.sin(w*t)/w

def color_phase(t:float,total:float,count:int,period:float=6.)->tuple[int,float]:
    if not (total>0 and count>=1):raise ValueError('invalid clock')
    t=min(total,max(0.,t));cycle=min(count-1,int(t*count/total))
    a=total*cycle/count;b=total*(cycle+1)/count
    u=(breathing_warp(t,period)-breathing_warp(a,period))/(breathing_warp(b,period)-breathing_warp(a,period))
    return cycle,min(1.,max(0.,u))

def smoothstep(u:float)->float:
    return u*u*(3-2*u)


def roundtrip_color_phase(t: float, total: float, display_seconds: int, period: float = 6.):
    """N complete out-and-back cycles; 2N one-way phases; original colors at every full-cycle boundary."""
    return color_phase(t, total, 2 * color_count(display_seconds), period)
