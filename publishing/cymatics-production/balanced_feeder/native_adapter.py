"""Future renderer adapter preserving the approved native optics and guard.

Do not modify archived native production files. A release runner imports the
correct source-specific native module and replaces its state provider with
this adapter. The native audio, source amplitude, caption, encode, resource
and QA gates remain unchanged. No media is read or written by this module.
"""
from fractions import Fraction
import math
import numpy as np
from balanced_feeder import Cadence, BalancedExchange

def create_state(native,hz,style):
    # Existing calibrated source field is verified against the requested carrier.
    # For a different source, require separately reviewed native module first.
    if native.FS!=48000 or native.FPS!=24 or native.CW!=6 or native.D!=960:
        raise ValueError('unsupported native optics/source clock')
    field=native.potential(float(hz),float(hz))[0]
    if not np.array_equal(field,native.V):
        raise ValueError('native source modal field mismatch')
    c=Cadence.create(hz,style,sample_rate=native.FS,fps=native.FPS,
                    leg_s=native.CW,period_s=native.PERIOD)
    # Retain native baseline, optics, same individual fine-grain splat & ring.
    x,y=native.baseline()
    return BalancedExchange(x,y,c,native.SEED,native.angle,native.D)

def color_clock(native,frame,total_frames,display_seconds,style):
    if total_frames<=0 or not 0<=frame<=total_frames or display_seconds<=0:raise ValueError('invalid duration/frame')
    if style=='short':
        # Same single palette throughout; native pulse is retained.
        return (0,0.)
    if style!='long':raise ValueError('invalid form')
    return native.color_phase(frame/native.FPS,total_frames/native.FPS,
                              2*native.color_count(display_seconds),native.CW)

class NativeBalancedRenderer:
    """In-memory frame facade for a reviewed native pixel canary or runner.
    Source-specific production runners preserve their envelope/header/encode
    pipeline and call .state.positions() + .phase() at each exact frame.
    This direct render helper is only for a frame already authorized for QA.
    """
    def __init__(self,native,hz,style,total_frames,display_seconds,production_guard=None):
        self.native=native; self.style=style
        self.total_frames=total_frames;self.display_seconds=display_seconds
        self.production_guard=production_guard
        self.state=create_state(native,hz,style)
    def phase(self,frame):
        return color_clock(self.native,frame,self.total_frames,self.display_seconds,self.style)
    def frame(self,frame):
        if not callable(self.production_guard):raise RuntimeError('original production resource guard is required')
        self.production_guard()
        leg,u=self.phase(frame)
        return self.native.render(self.state.positions(frame),frame,leg,u)
