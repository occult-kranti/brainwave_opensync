"""Font metrics and fail-closed typography tests; no media/art generation."""
import os,unittest,math
from typography_spec import alpha_at,layout,APPROVED_BADGES,check_fonts,SAFE_X
ROOT=os.environ.get('OPENSYNC_FONT_DIR')
class Test(unittest.TestCase):
    def test_alpha(self):
        self.assertEqual([alpha_at(t) for t in (0,2,3,4,5,6,7)],[1,1,.75,.5,.25,0,0])
        with self.assertRaises(ValueError):alpha_at(math.nan)
    @unittest.skipUnless(ROOT,'set OPENSYNC_FONT_DIR to locally installed OFL fonts')
    def test_fonts(self):self.assertEqual(len(check_fonts(ROOT)),4)
    @unittest.skipUnless(ROOT,'set OPENSYNC_FONT_DIR')
    def test_all_badges_sizes(self):
        for w,h in [(1080,1920),(720,1280),(540,960)]:
            for duration in APPROVED_BADGES:
                z=layout(ROOT,'180 Hz','BACK TO THE ROOM',duration,w,h)
                self.assertEqual(len(z),8)
                self.assertEqual(' '.join(q['text'] for q in z[3:5]),duration)
                self.assertGreater(z[3]['font_px'],z[2]['font_px'])
                self.assertEqual(z[3]['features'],['tnum'])
                self.assertTrue(all(SAFE_X[0]*w/1080-1<=q['box'][0] and q['box'][2]<=SAFE_X[1]*w/1080+1 for q in z))
    @unittest.skipUnless(ROOT,'set OPENSYNC_FONT_DIR')
    def test_specimen_positions(self):
        z=layout(ROOT,'180 Hz','BACK TO THE ROOM','44 seconds')
        self.assertEqual([q['font_px'] for q in z],[82,48,89,174,123,78,60,49])
        self.assertEqual(z[2]['box'],(121,777,939,842))
    @unittest.skipUnless(ROOT,'set OPENSYNC_FONT_DIR')
    def test_reject_unsafe(self):
        with self.assertRaises(ValueError):layout(ROOT,'180 Hz','BACK TO THE ROOM','3:33 mins')
        with self.assertRaises(ValueError):layout(ROOT,'180 Hz','BACK TO THE ROOM','44 seconds',1280,720)
        with self.assertRaises(ValueError):layout(ROOT,'180 Hz','X'*300,'44 seconds')
if __name__=='__main__':unittest.main(verbosity=2)
