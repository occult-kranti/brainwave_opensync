from pathlib import Path
import json, os, unittest
from PIL import Image
from sand_cover_v5 import render, dur_label, sha_file
BASE=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get('SAND_NATIVE_528',str(BASE.parent/'long_delivery/row016/016_Dense_Cymatics_528Hz_22m22s.mp4')))
PROOFS=Path(os.environ.get('SAND_COVER_PROOFS',str(BASE)))
class TestCover(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(dur_label('22:22'),1342)
        self.assertEqual(dur_label('5:55:55'),21355)
        for bad in ('11:77','22:','-1:11','1:70:01'):
            with self.assertRaises(ValueError): dur_label(bad)
    @unittest.skipUnless(SOURCE.is_file(), "Provide SAND_NATIVE_528 for native source tests")
    def test_wrong_duration_stops(self):
        with self.assertRaisesRegex(ValueError,'display label mismatch'):
            render(SOURCE,BASE/'BAD.jpg',528,528,'pure','Solfeggio Study','22:23',display_evidence='studio')
        self.assertFalse((BASE/'BAD.jpg').exists())
    @unittest.skipUnless(SOURCE.is_file(), "Provide SAND_NATIVE_528 for native source tests")
    def test_wrong_audio_stops(self):
        with self.assertRaisesRegex(ValueError,'frequency mismatch'):
            render(SOURCE,BASE/'BAD.jpg',440,440,'pure','Solfeggio Study','22:22',display_evidence='studio')
        self.assertFalse((BASE/'BAD.jpg').exists())
    @unittest.skipUnless(SOURCE.is_file(), "Provide SAND_NATIVE_528 for native source tests")
    def test_not_binaural_stops(self):
        with self.assertRaisesRegex(ValueError,'not verified two distinct channels'):
            render(SOURCE,BASE/'BAD.jpg',528,528,'binaural','Solfeggio Study','22:22',display_evidence='studio')
        self.assertFalse((BASE/'BAD.jpg').exists())
    def test_actual_receipts(self):
        fixtures=list(PROOFS.glob('*_Chakra_Tuning_Meditation.json'))
        if not fixtures: self.skipTest('Provide SAND_COVER_PROOFS for actual receipt tests')
        for f in fixtures:
            j=json.loads(f.read_text())
            self.assertEqual(j['actual_audio_mode'],'pure')
            self.assertEqual(j['relative_channel_delta'],0)
            self.assertEqual(j['literal_title'],'Chakra Tuning Meditation')
            self.assertEqual(j['peak_hz_left_right'],j['source_hz_left_right'])
            with Image.open(f.with_suffix('.jpg')) as im: self.assertEqual(im.size,(1280,720))
            self.assertEqual(sha_file(f.with_suffix('.jpg')),j['thumbnail_sha256'])
            with Image.open(f.with_name(f.stem+'_mobile.jpg')) as im: self.assertEqual(im.size,(320,180))
            self.assertLess(j['duration_badge_bbox'][2],628)
            self.assertAlmostEqual(dur_label(j['display_duration'])-j['encoded_seconds'],1)
if __name__=='__main__': unittest.main()
