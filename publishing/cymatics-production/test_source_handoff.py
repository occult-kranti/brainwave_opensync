"""Bounded source/clock assertions. No render/video generation."""
import hashlib,json,pathlib,subprocess,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parent
class SourceHandoff(unittest.TestCase):
 def test_archived_source_integrity(self):
  for item in json.loads((ROOT/'SOURCE_MANIFEST.json').read_text()):
   p=ROOT/item['path']
   self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),item['sha256'])
   self.assertEqual(len(p.read_bytes()),item['size'])
 def test_clocks_and_physics(self):
  code="""import numpy as np
from rhythmic_color import color_count, color_phase
from physics import potential
for length in (671,1342,2013,12813,25627,32949,40271):
 n=2*color_count(length); q=np.array([a+b for a,b in (color_phase(x,length,n,6) for x in np.linspace(0,length,10001))])
 assert np.min(np.diff(q))>=0 and q[0]==0 and q[-1]==n
for hz in (432.,136.1):
 v,x,y,d=potential(hz,hz); assert v.shape==(360,360) and np.isfinite(v).all()
"""
  for d in ['native010_transition','native010_production','native136']:
   subprocess.run([sys.executable,'-c',code],cwd=ROOT/d,check=True)
 def test_python_syntax(self):
  for p in ROOT.rglob('*.py'):compile(p.read_bytes(),str(p),'exec')
if __name__=='__main__':unittest.main()
