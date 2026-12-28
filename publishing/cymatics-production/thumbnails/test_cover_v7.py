import json, unittest, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from sand_cover_v7 import composition, plate_hue, sha_file
BASE=Path(__file__).resolve().parent
PROOFS=Path(os.environ.get('SAND_COVER_PROOFS',str(BASE)))
class TestV7(unittest.TestCase):
    def test_feather_no_panel(self):
        plate=Image.new('RGBA',(648,648),(0,0,0,0))
        ImageDraw.Draw(plate).ellipse((8,8,639,639), fill=(90,170,220,255))
        h,_=plate_hue(plate)
        out,receipt=composition(plate,h)
        self.assertFalse(receipt['synthetic_panel'])
        self.assertLessEqual(receipt['seam_mean_rgb_delta_top20'],1)
        self.assertGreater(receipt['brightness_weighted_source_retention'],.89)
        self.assertGreater(receipt['unchanged_plate_weight_fraction'],.72)
        self.assertTrue(np.array_equal(np.asarray(out)[360,800], [90,170,220]))
    def test_native_proof(self):
        f=PROOFS/'528Hz_Chakra_Tuning_Meditation_V7.json'
        if not f.exists(): self.skipTest('Supply SAND_COVER_PROOFS native receipt')
        j=json.loads(f.read_text())
        self.assertEqual(j['cover_version'],'V7')
        self.assertEqual(j['peak_hz_left_right'],[528,528])
        self.assertEqual(j['relative_channel_delta'],0)
        self.assertEqual(j['display_duration'],'22:22')
        self.assertEqual(j['duration_unit'],'MINS')
        self.assertEqual(sha_file(f.with_suffix('.jpg')),j['thumbnail_sha256'])
        self.assertGreaterEqual(min(j['metadata_contrast'].values()),4.5)
        self.assertGreater(j['composition']['brightness_weighted_source_retention'],.9)
        self.assertLessEqual(j['composition']['seam_mean_rgb_delta_top20'],1)
        with Image.open(f.with_name(f.stem+'_mobile.jpg')) as im: self.assertEqual(im.size,(320,180))
if __name__=='__main__': unittest.main()
