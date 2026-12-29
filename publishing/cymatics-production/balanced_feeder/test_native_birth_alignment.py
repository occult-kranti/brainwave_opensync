"""Source-native birth/first visible verification, no optical/video render."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import periodic_native_440 as p
from loading_rim import SOURCE_SPREAD,SUPPORT_FRACTION
from long_inner_rotation import future_loading_flow,long_angular_progress
from balanced_feeder import smoothstep
import math
def wrap(x):return (x+np.pi)%(2*np.pi)-np.pi
p.V,p.gx,p.gy,p.DETAILS=p.potential(417,424);p.GRADS=np.gradient(p.V,2.1/359)
bx,by=p.baseline()
for style in ['long','short']:
    st=future_loading_flow(bx,by,417,style,p.SEED,p.angle,p.D);c=st.c
    centers=np.array([p.angle(float(s)/c.sample_rate) for s in st.starts])
    birth_err=np.abs(wrap(st.theta-centers))
    assert len(st.starts)==len(st.theta)==len(set(st.slot.tolist()))
    assert float(birth_err.max())<=SOURCE_SPREAD+1e-12
    # Actual emitter origin is also inside the defined rail angular support.
    assert np.all(birth_err<np.pi*SUPPORT_FRACTION)
    seen={};first_errors=[];next_errors=[];bound_error=0.;mass_error=0
    for f in range(c.period_frames+math.ceil(c.travel_samples/c.sample_step)+1):
        base_x,base_y,w,ix,iy,mass,slots,ids=st.exchange(f)
        # Check each of first 3 visible frames at the event's own birth time:
        # current moving source point is NOT the comparison reference.
        aids,u=st.active(f);assert np.array_equal(aids,ids)
        abs_t=f*c.sample_step
        births=abs_t-np.rint(u*c.travel_samples).astype('i8')
        obs=np.arctan2(iy.astype('f8'),ix.astype('f8'))
        end=np.arctan2(base_y[slots],base_x[slots]).astype('f8')
        progress=long_angular_progress(u) if style=="long" else smoothstep(u)
        expected=st.theta[ids]+progress*wrap(end-st.theta[ids])
        bound_error=max(bound_error,float(np.max(np.abs(wrap(obs-expected)),initial=0)))
        assert bound_error<2e-6
        mass_error=max(mass_error,abs(float(w.sum(dtype='f8')+mass.sum(dtype='f8'))-st.n))
        assert mass_error<1e-4
        for j,(id_,birth) in enumerate(zip(ids,births)):
            if not (0<=birth<c.period_samples) or mass[j]<=1e-6:continue
            k=int(id_);count=seen.get(k,0)
            if count>=3:continue
            actual_center=p.angle(float(birth)/c.sample_rate)
            d=abs(float(wrap(obs[j]-actual_center)))
            # First-visible particle has begun the original inward travel.
            # Bound angular departure by the exact interpolation from its
            # own birth spread to the chosen resident slot, never the
            # moving head at current time.
            bound=abs(float(wrap(st.theta[k]-actual_center)))+float(progress[j])*abs(float(wrap(end[j]-st.theta[k])))
            assert d<=bound+2e-6
            if count==0:first_errors.append(d)
            else:next_errors.append(d)
            seen[k]=count+1
    for f in [0,1,36,144,288,360,720,1080,1439]:
        assert all(np.array_equal(a,b) for a,b in zip(st.positions(f),st.positions(f+1440)))
    a=np.asarray(first_errors);b=np.asarray(next_errors)
    assert len(a)==len(st.starts) and np.mean(a<=np.pi*SUPPORT_FRACTION)==1
    print(style,'events',len(st.starts),'birth_max_rad',float(birth_err.max()),'observed first visible',len(a),
          'first_visible_max_rad',float(a.max()),'first_visible_p95_rad',float(np.quantile(a,.95)),
          'first_visible_inside_head_support_pct',100*float(np.mean(a<=np.pi*SUPPORT_FRACTION)),
          'next_two_visible_max_rad',float(b.max()),'trajectory_error_rad',bound_error,
          'mass_error',mass_error,flush=True)
