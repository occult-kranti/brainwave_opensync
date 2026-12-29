import unittest
from forecast import Segment,forecast
class T(unittest.TestCase):
 def runf(self,segments,**kw):
  d=dict(seconds=12,audio_bytes=10_000,retained_new_bytes=0,scratch_bytes=100,free_bytes=1000*1024**2,floor_bytes=200*1024**2)
  d.update(kw); return forecast(segments,**d)
 def test_exact(self):
  r=self.runf([Segment(144,1000,2,True)])
  self.assertEqual(r['required_logical_frames'],288)
  self.assertEqual(r['video_payload_bytes'],2000)
 def test_bad_tail(self):
  with self.assertRaises(ValueError):self.runf([Segment(144,1000,1,True)])
 def test_unverified(self):
  with self.assertRaises(ValueError):Segment(144,1000,1,False)
 def test_reservation(self):
  r=self.runf([Segment(144,1000,2,True)],other_reserved_bytes=800*1024**2)
  self.assertFalse(r['direct_admit'])
 def test_direct_fits_only(self):
  r=self.runf([Segment(144,20_000_000,2,True)],free_bytes=120_000_000,floor_bytes=0)
  self.assertTrue(r['direct_admit']); self.assertFalse(r['staged_admit'])
 def test_no_negative(self):
  with self.assertRaises(ValueError):self.runf([Segment(144,1000,2,True)],scratch_bytes=-1)
if __name__=='__main__':unittest.main()
