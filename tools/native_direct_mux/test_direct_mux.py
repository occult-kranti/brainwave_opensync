import unittest
from direct_mux import Stock,schedule,command
class T(unittest.TestCase):
 def stock(self,**kw):
  d=dict(relative_path='v0.mp4',seconds=6,sha256='a'*64,cfg_sha256='b'*64,seam_receipt_sha256='c'*64,packet_count=144,no_b_frames=True,exact_closed_gop=True);d.update(kw);return Stock(**d)
 def test_schedule(self):self.assertEqual(schedule([self.stock(),self.stock(relative_path='v1.mp4')],seconds=12),'ffconcat version 1.0\nfile v0.mp4\nduration 6\nfile v1.mp4\nduration 6\n')
 def test_cfg(self):
  with self.assertRaises(ValueError):schedule([self.stock(),self.stock(cfg_sha256='d'*64)],seconds=12)
 def test_no_b(self):
  with self.assertRaises(ValueError):self.stock(no_b_frames=False)
 def test_injection(self):
  with self.assertRaises(ValueError):self.stock(relative_path='v0.mp4\nfile evil')
 def test_parent(self):
  with self.assertRaises(ValueError):self.stock(relative_path='../stock.mp4')
 def test_bad_tail(self):
  with self.assertRaises(ValueError):self.stock(packet_count=145)
 def test_command(self):
  c=command('stock.txt','native.m4a','new.tmp.mp4')
  self.assertIn('-n',c);self.assertNotIn('-shortest',c);self.assertNotIn('-t',c)
if __name__=='__main__':unittest.main()
