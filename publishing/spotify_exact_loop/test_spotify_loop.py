import unittest, tempfile, numpy as np
from pathlib import Path
import spotify_loop as m
class Tests(unittest.TestCase):
    def test_periodic_source(self):
        f=np.stack([np.full((3,4,3),int(100+40*np.sin(2*np.pi*(i%12)/12)),np.uint8) for i in range(36)])
        r=m.choose_loop(f,12,4)
        self.assertEqual(r['source_frames'],12)
        self.assertEqual(r['recurrence_mean_rgb'],0)
        self.assertEqual(r['velocity_error_rgb'],0)
    def test_unclosed_motion_holds(self):
        f=np.stack([np.full((3,4,3),i*3,np.uint8) for i in range(36)])
        with self.assertRaisesRegex(RuntimeError,'NO CERTIFIED RECURRENCE'):m.choose_loop(f,12,4)
    def test_short_source_holds(self):
        with self.assertRaises(ValueError):m.choose_loop(np.zeros((10,3,4,3),np.uint8),12,4)
    def test_integer_duration(self):
        self.assertEqual(m.SECONDS//m.LOOP_SECONDS,72)
        self.assertEqual(m.LOOP_FRAMES*72,43200)
        self.assertEqual(m.LOOP_FRAMES/m.FPS,m.LOOP_SECONDS)
    def test_guard_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):m.guard(d,10**15)
    def test_same_size_different_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a';b=Path(d)/'b';a.write_bytes(b'abc');b.write_bytes(b'abd')
            self.assertNotEqual(m.sha(a),m.sha(b))
    def test_packet_repetition_exact(self):
        a={'pts':'0','dts':'0','duration':'1000','data_hash':'SHA256:one','size':'7','flags':'K__'}
        b=dict(a,pts='600000',dts='600000')
        self.assertEqual(m.verify_video_rows([a,b],[a],2),2)
        with self.assertRaises(RuntimeError):m.verify_video_rows([a,dict(b,data_hash='bad')],[a],2)
        with self.assertRaises(RuntimeError):m.verify_video_rows([a,dict(b,dts='1')],[a],2)
        with self.assertRaises(RuntimeError):m.verify_video_rows([a],[a],2)
        with self.assertRaises(RuntimeError):m.verify_video_rows([a,b,b],[a],2)
if __name__=='__main__':unittest.main()
