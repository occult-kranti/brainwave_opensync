"""Future LONG only: one exact slow clockwise inner plate turn per 60s.
Rail and independent 6s CW/6s CCW optical feeder DO NOT rotate with the
inner plate. This is modeled visualization, not a physical measurement.
"""
import math
import numpy as np
from balanced_feeder import BalancedExchange,smoothstep
from stationary_flow import StationaryFlowCadence
from loading_rim import AlignedLoadingExchange,SOURCE_SPREAD

INNER_TURN_S=60

def _rotate(x,y,phase):
    # Screen coordinates: +y points down, so positive angle is clockwise.
    a,b=math.cos(phase),math.sin(phase)
    return (a*x-b*y).astype('f4'),(b*x+a*y).astype('f4')

def long_angular_progress(u):
    """Start inward along the birth ray, then gently curve toward resident."""
    return smoothstep(np.clip((u-.20)/.80,0,1))

def phase_at_frame(frame,cadence):
    if cadence.period_s!=INNER_TURN_S or cadence.leg_s!=6:
        raise ValueError('native long mode requires 60s full rotation and 6s feeder')
    return 2*math.pi*(int(frame)%cadence.period_frames)/cadence.period_frames

class RotatingInnerLoadingExchange(BalancedExchange):
    """World-space incoming paths against a slowly rotating inner field.

    The resident nodal field rotates once per 60 seconds. For unique matching,
    a feeder event selects a resident in co-rotating coordinates at its
    intended arrival time. Its ACTUAL birth position is then restored to
    the independent world-space feeder angle with the same +/- .03rad spread.
    The trajectory uses that fixed birth angle, the current rotated resident
    and smoothstep progress; the endpoint matches resident position/velocity.

    Occupancy lookup is performed in the inverse-rotated native spatial grid,
    which is an exact isometry, not a stale world-space grid. Pair inhibition
    uses actual world coordinates. Total per-slot and global mass is preserved.
    """
    def __init__(self,base_x,base_y,cadence,seed,angle_fn,diameter_px=960):
        if cadence.style!='long' or cadence.period_s!=60 or cadence.leg_s!=6:
            raise ValueError('rotating interior is LONG only, 60s/6s')
        travel=cadence.travel_samples/cadence.sample_rate
        def selection_angle(t):
            # Pick a local resident angle so it is near the world-space
            # launch ray when this event reaches it, not near a stale field.
            return angle_fn(t)-2*math.pi*((t+travel)%60.)/60.
        super().__init__(base_x,base_y,cadence,seed,selection_angle,diameter_px)
        t=self.starts.astype('f8')/cadence.sample_rate
        local=np.asarray([selection_angle(v) for v in t],dtype='f8')
        world=np.asarray([angle_fn(v) for v in t],dtype='f8')
        delta=(self.theta-local+np.pi)%(2*np.pi)-np.pi
        self.theta=world+delta*(SOURCE_SPREAD/.12)
        # Avoid matched slots in the dense outermost band: those trajectories
        # can remain collision-suppressed instead of visibly falling inward.
        # Preserve existing good unique assignments; reassign only near-rail
        # ones to unreserved interior residents nearest the arrival ray.
        radial=np.hypot(self.x,self.y)
        bad=np.flatnonzero(radial[self.slot]>.940)
        if len(bad):
            available=radial<=.940
            available[self.slot[radial[self.slot]<=.940]]=False
            angles=np.arctan2(self.y,self.x)
            for event in bad:
                nearest=np.flatnonzero(available)
                if not len(nearest):raise RuntimeError('insufficient interior resident slots')
                distances=np.abs((angles[nearest]-local[event]+np.pi)%(2*np.pi)-np.pi)
                slot=nearest[np.argmin(distances)]
                self.slot[event]=slot;available[slot]=False
        if len(set(self.slot.tolist()))!=len(self.slot):
            raise RuntimeError('nonunique matched resident slots')
        if np.max(np.abs(self.theta-world))>SOURCE_SPREAD+1e-12:
            raise RuntimeError('world-space birth origin mismatch')
    def receipt(self):
        r=super().receipt();r.update({'inner_rotation_seconds':60,'inner_rotation_direction':'clockwise','outer_rail_stationary':True,'world_birth_max_spread_rad':SOURCE_SPREAD,'inverse_rotating_occupancy_grid':True});return r
    def local_base(self,frame):
        return BalancedExchange.base(self,frame)
    def base(self,frame):
        return _rotate(*self.local_base(frame),phase_at_frame(frame,self.c))
    def exchange(self,frame):
        # Pure deterministic source-frame function with co-rotating lookup.
        phase=phase_at_frame(frame,self.c)
        lx,ly=self.local_base(frame)
        bx,by=_rotate(lx,ly,phase)
        ids,u=self.active(frame);slots=self.slot[ids]
        if len(set(slots.tolist()))!=len(slots):
            raise RuntimeError('simultaneous exchange of same resident')
        p=smoothstep(u)
        end_r=np.hypot(bx[slots],by[slots]);end_a=np.arctan2(by[slots],bx[slots])
        diff=(end_a-self.theta[ids]+np.pi)%(2*np.pi)-np.pi
        a=self.theta[ids]+long_angular_progress(u)*diff
        r=self.radius[ids]+p*(end_r-self.radius[ids])
        ix=(r*np.cos(a)).astype('f4');iy=(r*np.sin(a)).astype('f4')
        # Transform the world incoming query back to the stationary native
        # local grid before the original neighborhood/packing inhibition.
        qx,qy=_rotate(ix,iy,-phase)
        mass=p.copy()*self.occupied(qx,qy,lx,ly,slots)
        if len(ids)>1:
            dist=np.hypot(ix[:,None]-ix[None,:],iy[:,None]-iy[None,:])
            np.fill_diagonal(dist,np.inf)
            mass*=smoothstep((np.min(dist,axis=1)-self.min_distance)/self.min_distance)
        mass=np.clip(mass,0,1).astype('f4')
        wt=np.ones(self.n,dtype='f4');wt[slots]=1-mass
        return bx,by,wt,ix,iy,mass,slots,ids

def future_loading_flow(base_x,base_y,source_hz,style,seed,angle_fn,diameter_px=960,**kwargs):
    """Owner's future mode selector: LONG rotates interior, SHORT stays fixed."""
    c=StationaryFlowCadence.create(source_hz,style,**kwargs)
    if style=='long':return RotatingInnerLoadingExchange(base_x,base_y,c,seed,angle_fn,diameter_px)
    return AlignedLoadingExchange(base_x,base_y,c,seed,angle_fn,diameter_px)
