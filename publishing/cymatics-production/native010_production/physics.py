"""Virtual clamped circular thin plate; illustrative, not calibrated laboratory cymatics."""
import numpy as np
from scipy.special import jv,iv
from scipy.optimize import brentq
from functools import lru_cache
E=69e9; R=.19; H=.0009; RHO=2700.; NU=.33; D=E*H**3/(12*(1-NU**2)); SCALE=np.sqrt(D/(RHO*H))/(2*np.pi*R**2); ZETA=.028
@lru_cache(None)
def modes():
 out=[]; grid=np.linspace(.5,25,600)
 for m in range(10):
  fn=lambda k:jv(m+1,k)*iv(m,k)+jv(m,k)*iv(m+1,k)
  z=[brentq(fn,x,y) for x,y in zip(grid[:-1],grid[1:]) if fn(x)*fn(y)<0]
  for n,k in enumerate(z[:6],1):out.append((m,n,float(k),float(SCALE*k*k)))
 return tuple(out)
@lru_cache(None)
def basis(m,n,k,angle=0.):
 g=np.linspace(-1.05,1.05,360,dtype=np.float32);xx,yy=np.meshgrid(g,g);r=np.hypot(xx,yy);theta=np.arctan2(yy,xx); radial=jv(m,k*r)-jv(m,k)*iv(m,k*r)/iv(m,k);v=radial*np.cos(m*(theta-angle));v[r>1.]=0;v/=max(.0001,np.max(np.abs(v)));return v.astype(np.float32)
def response(freq):
 w=2*np.pi*freq; scores=[]
 for m,n,k,f in modes():
  wi=2*np.pi*f; # weak-symmetry-breaking point drive; modeled response magnitude, no calibration claim
  c=1/(1+.08*m+.12*n);amp=c/np.sqrt((wi*wi-w*w)**2+(2*ZETA*wi*w)**2);scores.append((amp,m,n,k,f))
 scores.sort(reverse=True);top=scores[:3]; maxa=top[0][0];return [(m,n,k,f,float(a/maxa)) for a,m,n,k,f in top]
def potential(left_hz,right_hz,angle=0.):
 # Separate carriers: combine their time-averaged modal power, not an assumed physical stereo beat.
 arr=[];stat=[]
 for f in [left_hz,right_hz]:
  pairs=response(f);u=np.zeros((360,360),np.float32)
  for j,(m,n,k,fr,a) in enumerate(pairs):u+=a*basis(m,n,k,float(angle))*(1 if j%2==0 else -.7)
  arr.append(u*u);stat.append([dict(m=m,n=n,eigen_hz=fr,normalized_response=a) for m,n,k,fr,a in pairs]);
 V=(arr[0]+arr[1])*.5;V/=max(.0001,float(V.max()));gy,gx=np.gradient(V,2.1/359);return V.astype(np.float32),gx.astype(np.float32),gy.astype(np.float32),stat
