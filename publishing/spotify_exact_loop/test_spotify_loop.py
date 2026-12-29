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

    def test_encoded_static_hold_even_when_recurrence_accepts(self):
        f=np.full((710,3,4,3),30,np.uint8)
        self.assertEqual(m.choose_loop(f,597)['recurrence_mean_rgb'],0)
        r=m.motion_receipt(f[:600])
        self.assertIn('STATIC_PERIOD',r['flags'])
        self.assertEqual(r['status'],'VISUAL_INTERIOR_REVIEW_REQUIRED')
    def test_encoded_one_frame_spike_holds_even_when_seam_accepts(self):
        f=np.full((710,3,4,3),30,np.uint8)
        f[300]=225
        self.assertEqual(m.choose_loop(f,597)['recurrence_mean_rgb'],0)
        r=m.motion_receipt(f[:600])
        self.assertIn('ABRUPT_INTERIOR_CHANGE',r['flags'])
        self.assertEqual(r['flagged_transition_count'],2)
        self.assertEqual([x['to_frame'] for x in r['candidate_transitions']],[300,301])
    def test_normal_smooth_motion_passes(self):
        f=np.stack([np.full((3,4,3),round(100+40*np.sin(2*np.pi*i/100)),np.uint8) for i in range(600)])
        r=m.motion_receipt(iter(f))
        self.assertEqual(r['status'],'INTERIOR_MOTION_QA_PASS')
        self.assertGreater(r['active_adjacent_fraction'],.8)
        self.assertEqual(r['flags'],[])
    def test_moving_period_with_spike_holds(self):
        f=np.stack([np.full((3,4,3),round(100+40*np.sin(2*np.pi*i/100)),np.uint8) for i in range(600)])
        f[350]=240
        self.assertIn('ABRUPT_INTERIOR_CHANGE',m.motion_receipt(f)['flags'])
    def test_interior_freeze_and_truncation(self):
        f=np.stack([np.full((3,4,3),round(100+40*np.sin(2*np.pi*i/100)),np.uint8) for i in range(600)])
        f[200:250]=f[200]
        self.assertIn('INTERIOR_FREEZE',m.motion_receipt(f)['flags'])
        with self.assertRaisesRegex(ValueError,'frame count'):m.motion_receipt(f[:599])
        with self.assertRaisesRegex(ValueError,'extra'):m.motion_receipt(np.concatenate([f,f[:1]]))
    def test_seam_gate_holds_before_packet_mux(self):
        from unittest.mock import patch
        probe={'streams':[{'codec_type':'video','width':1920,'height':1080,'nb_frames':'600','duration':'25','r_frame_rate':'24'}]}
        with patch.object(m,'guard'),patch.object(m,'probe',return_value=probe),patch.object(m,'vframes',return_value=np.zeros((4,3,4,3),np.uint8)),patch.object(m,'encoded_period_motion',return_value={'flags':['STATIC_PERIOD']}),patch.object(m,'stream_packets') as packets:
            with self.assertRaisesRegex(RuntimeError,'ENCODED INTERIOR REVIEW HOLD'):m.seam_receipt(Path('mock.mp4'),Path('.'))
            packets.assert_not_called()

if __name__=='__main__':unittest.main()
