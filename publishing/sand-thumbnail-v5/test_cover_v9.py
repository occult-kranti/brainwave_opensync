import json, unittest, os
from pathlib import Path
from PIL import Image, ImageDraw
from sand_cover_v9 import adjacent_layout, sha_file, render
BASE=Path(__file__).resolve().parent
PROOFS=Path(os.environ.get('SAND_COVER_PROOFS',str(BASE)))
SOURCE=Path(os.environ.get('SAND_NATIVE_528',str(BASE.parent/'long_delivery/row016/016_Dense_Cymatics_528Hz_22m22s.mp4')))
class TestV9(unittest.TestCase):
    def test_responsive_layout(self):
        draw=ImageDraw.Draw(Image.new('RGB',(1280,720)))
        for freq in ('528 Hz','136.1 Hz','7.83 Hz','1000 Hz'):
            for label in ('22:22','11:11:11','5:55:55'):
                m=adjacent_layout(draw,freq,label)
                self.assertLessEqual(56+draw.textlength(freq,font=m['hz_font'])+26,m['x'])
                self.assertEqual(m['x']+m['width'],604)
                self.assertGreaterEqual(m['hz_font'].size,64)
                self.assertGreaterEqual(m['pill_font'].size,28)
    @unittest.skipUnless(SOURCE.is_file(),'Supply SAND_NATIVE_528')
    def test_no_ads_badge_omitted_without_attestation(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            j=render(SOURCE,Path(t)/'test.jpg',528,528,'pure','Solfeggio Study','22:22',display_evidence='studio')
            self.assertIsNone(j['no_ads_added_badge_bbox'])
            self.assertFalse(j['platform_ads_guarantee'])
    def test_native_proof(self):
        f=PROOFS/'528Hz_Chakra_Tuning_Meditation_V9.json'
        if not f.exists(): self.skipTest('Supply actual receipt')
        j=json.loads(f.read_text())
        self.assertEqual(j['cover_version'],'V9')
        self.assertEqual(j['peak_hz_left_right'],[528,528])
        self.assertEqual(j['relative_channel_delta'],0)
        self.assertEqual(j['display_duration'],'22:22')
        self.assertEqual(j['duration_unit'],'MINS')
        self.assertEqual(sha_file(f.with_suffix('.jpg')),j['thumbnail_sha256'])
        self.assertGreaterEqual(min(j['metadata_contrast'].values()),4.5)
        self.assertTrue(j['creator_no_ads_evidence'])
        self.assertFalse(j['platform_ads_guarantee'])
        self.assertLess(j['duration_badge_bbox'][3],j['no_ads_added_badge_bbox'][1])
        self.assertGreater(j['composition']['brightness_weighted_source_retention'],.9)
    def test_native_om(self):
        f=PROOFS/'136p1Hz_Chakra_Tuning_Meditation_V9.json'
        if not f.exists(): self.skipTest('Supply actual OM receipt')
        j=json.loads(f.read_text())
        self.assertEqual(j['peak_hz_left_right'],[136.1,136.1])
        self.assertEqual(j['relative_channel_delta'],0)
        self.assertEqual(j['display_duration'],'33:33')
        self.assertEqual(j['encoded_seconds'],2012)
        self.assertEqual(sha_file(f.with_suffix('.jpg')),j['thumbnail_sha256'])
        self.assertGreaterEqual(min(j['metadata_contrast'].values()),4.5)
        self.assertFalse(j['platform_ads_guarantee'])
        self.assertGreater(j['composition']['brightness_weighted_source_retention'],.9)
if __name__=='__main__': unittest.main()
