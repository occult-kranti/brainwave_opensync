"""Fixed-mass, periodic native sand exchange. No media I/O.

The outer ring remains the original renderer's constant optical layer. The
resident slots are permanent. An incoming grain is visible only with a smooth
weight taken from its matched resident; the old grain invisibly recycles to
the reservoir, and the slot ends at its original nodal position. Fractional
weights use the original fine-grain splat/kernel, never a larger particle.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np

def smoothstep(v):
    v=np.clip(v,0.,1.)
    return v*v*(3.-2.*v)

def ceil_div(a,b):
    return (a+b-1)//b

@dataclass(frozen=True)
class Cadence:
    hz: Fraction
    style: str
    sample_rate: int=48000
    fps: int=24
    leg_s: int=6
    period_s: int=60
    def __post_init__(self):
        if self.style not in ('long','short'): raise ValueError('long or short')
        if self.hz<=0 or self.sample_rate<=0 or self.fps<=0 or self.sample_rate%self.fps:
            raise ValueError('positive rate and integer source samples/frame required')
        if self.period_s%(2*self.leg_s) or (self.hz*self.period_s).denominator!=1:
            raise ValueError('period must close both carrier and alternating feeder')
    @property
    def period_samples(self): return self.period_s*self.sample_rate
    @property
    def period_frames(self): return self.period_s*self.fps
    @property
    def cycles(self): return int(self.hz*self.period_s)
    @property
    def event_rate(self): return 12 if self.style=='long' else 24
    @property
    def travel_samples(self): return self.sample_rate*(120 if self.style=='long' else 65)//100
    @property
    def sample_step(self): return self.sample_rate//self.fps
    def clock(self,nslots):
        # Each event is linked to an integer carrier cycle; a ceiling to the
        # next source sample incurs at most one sample of phase error.
        n=min(self.cycles,self.period_s*self.event_rate,nslots)
        if n<=0: raise ValueError('empty slot set')
        cycles=np.arange(n,dtype=np.int64)*self.cycles//n
        starts=(cycles*self.sample_rate*self.hz.denominator+self.hz.numerator-1)//self.hz.numerator
        if len(starts)>1 and not np.all(np.diff(starts)>0): raise ValueError('non-distinct event samples')
        return cycles,starts
    @classmethod
    def create(cls,hz,style,**kwargs):
        return cls(Fraction(str(hz)),style,**kwargs)

class BalancedExchange:
    """Pure function of absolute source frame; no incremental reset or RNG step.

    Source positions are native baseline grain locations and jitter phases.
    Events use unique resident slots per periodic schedule; incoming trajectories
    are smooth, not distinct larger particles. Max active count is bounded by
    event cadence and travel duration. Mass is conserved per resident slot.
    """
    def __init__(self,base_x,base_y,cadence,seed,angle_fn,diameter_px=960):
        self.c=cadence
        self.x=np.asarray(base_x,dtype=np.float32).copy()
        self.y=np.asarray(base_y,dtype=np.float32).copy()
        if self.x.ndim!=1 or self.x.shape!=self.y.shape or len(self.x)<1 or not np.all(np.isfinite(self.x)) or not np.all(np.isfinite(self.y)):
            raise ValueError('finite matching baseline arrays required')
        if np.max(np.hypot(self.x,self.y))>.976: raise ValueError('baseline outside native plate')
        self.n=len(self.x)
        self.seed=int(seed)
        self.min_distance=4./diameter_px  # two native pixels in normalized plate coordinates
        self.cycles,self.starts=self.c.clock(self.n)
        rng=np.random.default_rng(self.seed+0xC10CE)
        self.bph=rng.uniform(0,2*np.pi,self.n).astype('f4')
        self.bph2=rng.uniform(0,2*np.pi,self.n).astype('f4')
        # Match unique slots to feeder angle with deterministic sector queues.
        theta=np.arctan2(self.y,self.x); bins=48
        idx=np.floor((theta+np.pi)*bins/(2*np.pi)).astype(int)%bins
        perm=rng.permutation(self.n)
        queues=[list(perm[idx[perm]==i]) for i in range(bins)]
        self.slot=[];self.theta=[]
        for start in self.starts:
            # Fine-grain dispersion about the existing alternating feeder.
            a=angle_fn(float(start)/self.c.sample_rate)
            a+=float(rng.uniform(-.12,.12))
            k=int(math.floor((a+math.pi)*bins/(2*np.pi)))%bins
            order=sorted(range(bins),key=lambda i:min((i-k)%bins,(k-i)%bins))
            match=next((i for i in order if queues[i]),None)
            if match is None:raise RuntimeError('no available resident')
            self.slot.append(queues[match].pop())
            self.theta.append(a)
        self.slot=np.asarray(self.slot,dtype=np.int64)
        self.theta=np.asarray(self.theta,dtype=np.float64)
        # Ring source location stays within the existing plate; no size inflation.
        self.radius=rng.uniform(.979,.989,len(self.starts)).astype('f4')
        self._starts_ext=np.r_[self.starts-self.c.period_samples,self.starts]
        # Fixed spatial grid of baseline grains. Native bounded jitter is
        # accounted for during local-neighbor search (no all-pairs query).
        self.grid={}
        keys=np.floor((np.c_[self.x,self.y]+1.)/self.min_distance).astype(int)
        for j,k in enumerate(keys):
            self.grid.setdefault(tuple(k),[]).append(j)
        self.search_cells=int(math.ceil((2*self.min_distance+math.sqrt(2)*.0019)/self.min_distance))+1
    def occupied(self,ix,iy,bx,by,slots):
        nearest=np.full(len(ix),np.inf)
        for i,(x,y,slot) in enumerate(zip(ix,iy,slots)):
            gx,gy=np.floor((np.array([x,y])+1.)/self.min_distance).astype(int)
            z=self.search_cells
            neighbors=[]
            for a in range(gx-z,gx+z+1):
                for b in range(gy-z,gy+z+1):
                    neighbors.extend(self.grid.get((a,b),()))
            if neighbors:
                ids=np.asarray(neighbors,dtype=np.int64)
                ids=ids[ids!=slot]
                if len(ids):nearest[i]=float(np.min(np.hypot(bx[ids]-x,by[ids]-y)))
        # Existing dense native nodal patches stay unchanged; incoming grain
        # fades toward its matched resident when the local packing is crowded.
        return smoothstep((nearest-self.min_distance)/self.min_distance)
    def base(self,frame):
        f=int(frame)%self.c.period_frames
        ph=2*np.pi*f/(self.c.leg_s*self.c.fps)
        x=(self.x+.0019*np.sin(ph+self.bph)).astype('f4')
        y=(self.y+.0019*np.cos(ph+self.bph2)).astype('f4')
        d=np.maximum(1,np.hypot(x,y)/.975)
        return x/d,y/d
    def active(self,frame):
        t=(int(frame)%self.c.period_frames)*self.c.sample_step
        starts=self._starts_ext
        lo=np.searchsorted(starts,t-self.c.travel_samples,side='right')
        hi=np.searchsorted(starts,t,side='right')
        pos=np.arange(lo,hi,dtype=np.int64)
        ids=pos%len(self.starts)
        u=(t-starts[pos])/self.c.travel_samples
        return ids,u
    def exchange(self,frame):
        bx,by=self.base(frame)
        ids,u=self.active(frame)
        slots=self.slot[ids]
        if len(set(slots.tolist()))!=len(slots): raise RuntimeError('simultaneous exchange of same resident')
        s=smoothstep(u)
        end_r=np.hypot(bx[slots],by[slots])
        end_angle=np.arctan2(by[slots],bx[slots])
        diff=(end_angle-self.theta[ids]+np.pi)%(2*np.pi)-np.pi
        a=self.theta[ids]+s*diff
        r=self.radius[ids]+s*(end_r-self.radius[ids])
        ix=(r*np.cos(a)).astype('f4');iy=(r*np.sin(a)).astype('f4')
        # A zero mass at birth hides the recycle. Pairwise soft inhibition
        # prevents simultaneous travelling grains becoming a bright cluster.
        mass=s.copy()*self.occupied(ix,iy,bx,by,slots)
        if len(ids)>1:
            dist=np.hypot(ix[:,None]-ix[None,:],iy[:,None]-iy[None,:])
            np.fill_diagonal(dist,np.inf)
            nearest=np.min(dist,axis=1)
            mass*=smoothstep((nearest-self.min_distance)/self.min_distance)
        mass=np.clip(mass,0,1).astype('f4')
        wt=np.ones(self.n,dtype='f4')
        wt[slots]=1-mass
        return bx,by,wt,ix,iy,mass,slots,ids
    def positions(self,frame,intro=False):
        # intro is accepted for native renderer compatibility; no global reset.
        bx,by,w,ix,iy,m,_,_=self.exchange(frame)
        return np.r_[bx,ix],np.r_[by,iy],np.r_[w,m]
    def particle_ids(self,frame):
        # Stable resident identities and unique per-cycle rotating pool IDs.
        # Moving IDs never enter the ring layer; when the transfer completes,
        # the old optical identity is retired and the matched slot remains.
        ids,_=self.active(frame)
        return np.arange(self.n,dtype=np.int64),self.n+ids
    def receipt(self):
        return {'resident_slots':self.n,'event_count':len(self.starts),'period_frames':self.c.period_frames,
          'source_samples_per_frame':self.c.sample_step,'carrier_cycles_per_period':self.c.cycles,
          'transfer_seconds':self.c.travel_samples/self.c.sample_rate,'nominal_events_per_second':self.c.event_rate,
          'max_simultaneous_bound':int(np.ceil(self.c.travel_samples/(self.c.period_samples/len(self.starts))))+2,
          'per_slot_max_weight':1.0,'no_visible_reset':True,'fixed_ring':True,
          'id_rule':'stable resident slot; deterministic periodic reservoir exchange ID; inactive reservoir has no optical weight'}
