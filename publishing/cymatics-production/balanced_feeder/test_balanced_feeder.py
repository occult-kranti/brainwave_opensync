from fractions import Fraction
import importlib
import math
import numpy as np
import unittest
from balanced_feeder import Cadence,BalancedExchange
from native_adapter import color_clock,create_state,NativeBalancedRenderer

def angle(t):
    leg=int(t//6); u=(t%6)/6
    return -math.pi/2+2*math.pi*(1-u if leg%2 else u)

def state(hz,style,n=2400):
    r=np.random.default_rng(42)
    q=r.uniform(0,2*np.pi,n);rad=np.sqrt(r.random(n))*.97
    return BalancedExchange(rad*np.cos(q),rad*np.sin(q),
                            Cadence.create(hz,style),123,angle)
class TestExchange(unittest.TestCase):
    def test_frequency_clock(self):
        for hz in ('432','136.1'):
            for style in ('long','short'):
                c=Cadence.create(hz,style);cycles,starts=c.clock(2400)
                self.assertEqual(c.period_frames,1440)
                self.assertEqual(c.period_samples,2880000)
                self.assertEqual(Fraction(hz)*60,c.cycles)
                self.assertEqual(len(cycles),720 if style=='long' else 1440)
                for cyc,start in zip(cycles,starts):
                    err=Fraction(int(start),c.sample_rate)-Fraction(int(cyc),1)/c.hz
                    self.assertTrue(0<=err<Fraction(1,c.sample_rate))
        with self.assertRaises(ValueError):Cadence.create('7.83','long')  # require a newly reviewed period
    def test_mass_density_particles_and_recycling(self):
        for hz in ('432','136.1'):
          for style in ('long','short'):
            s=state(hz,style)
            bound=s.receipt()['max_simultaneous_bound']
            self.assertEqual(len(set(s.slot)),len(s.slot))
            for f in range(1440):
                bx,by,w,ix,iy,m,slots,ids=s.exchange(f)
                self.assertTrue(np.all((w>=0)&(w<=1)))
                self.assertTrue(np.all((m>=0)&(m<=1)))
                self.assertTrue(np.allclose(w[slots]+m,1,atol=1e-7))
                self.assertAlmostEqual(float(w.sum(dtype='f8')+m.sum(dtype='f8')),s.n,places=5)
                self.assertLessEqual(len(m),bound)
                resident,moving=s.particle_ids(f)
                self.assertEqual(len(set(np.r_[resident,moving])),len(resident)+len(moving)) if f%144==0 else None
                self.assertTrue(np.all(np.hypot(ix,iy)<=.9891))
                visible=m>1e-7
                if f%36==0:
                    for x,y,slot in zip(ix[visible],iy[visible],slots[visible]):
                        d=np.hypot(bx-x,by-y);d[slot]=np.inf
                        self.assertGreaterEqual(float(d.min())+1e-7,s.min_distance)
                if visible.sum()>1:
                    xx,yy=ix[visible],iy[visible]
                    d=np.hypot(xx[:,None]-xx[None,:],yy[:,None]-yy[None,:])
                    np.fill_diagonal(d,np.inf)
                    self.assertGreaterEqual(float(d.min())+1e-7,s.min_distance)
            for f in (0,1,71,143,144,719,720,721,1439):
                self.assertTrue(all(np.array_equal(a,b) for a,b in zip(s.positions(f),s.positions(f+1440))))
    def test_subtle_faster_short(self):
        l=state('432','long');s=state('432','short')
        self.assertGreater(len(s.starts),len(l.starts))
        self.assertLess(s.c.travel_samples,l.c.travel_samples)
        self.assertLessEqual(s.receipt()['max_simultaneous_bound'],20)
        self.assertLessEqual(l.receipt()['max_simultaneous_bound'],18)
    def test_determinism(self):
        a=state('136.1','short'); b=state('136.1','short')
        self.assertTrue(np.array_equal(a.slot,b.slot))
        self.assertTrue(all(np.array_equal(x,y) for x,y in zip(a.positions(1439),b.positions(1439))))
    def test_fixed_short_palette(self):
        # synthetic native clock stub; native color_count reference tested separately
        class P:
            FPS=24;CW=6
            def color_count(self,seconds):return 3
            def color_phase(self,t,dur,count,cw):
                x=t/dur*count;leg=min(count-1,int(x));return leg,x-leg
        p=P()
        for f in (0,1,4823):
            self.assertEqual(color_clock(p,f,4824,201,'short'),(0,0.))
        self.assertEqual(color_clock(p,4824,4824,201,'long'),(5,1.))
    def test_native_adapter_source_and_guard(self):
        class Native:
            FS=48000; FPS=24; CW=6; D=960; SEED=123; PERIOD=60
            V=np.ones((3,3),'f4')*432
            @staticmethod
            def potential(l,r): return (np.ones((3,3),'f4')*l,)
            @staticmethod
            def baseline():
                q=np.linspace(0,2*np.pi,1800,endpoint=False)
                return .8*np.cos(q),.8*np.sin(q)
            angle=staticmethod(angle)
            @staticmethod
            def render(*args):raise AssertionError('must not render')
        p=Native()
        self.assertEqual(create_state(p,432,'short').n,1800)
        with self.assertRaisesRegex(ValueError,'field mismatch'):create_state(p,136.1,'short')
        facade=NativeBalancedRenderer(p,432,'short',1704,71)
        with self.assertRaisesRegex(RuntimeError,'resource guard'):facade.frame(0)
if __name__=='__main__':unittest.main()
