from pathlib import Path
import colorsys, json, os, unittest
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from sand_cover_v6 import render, dur_label, duration_unit, sha_file, plate_hue, hsv_tint, contrast, PANEL, W, H, BOLD, dimensional_text, font_fit
BASE=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get('SAND_NATIVE_528',str(BASE.parent/'long_delivery/row016/016_Dense_Cymatics_528Hz_22m22s.mp4')))
PROOFS=Path(os.environ.get('SAND_COVER_PROOFS',str(BASE)))
class TestCoverV6(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(dur_label('22:22'),1342)
        self.assertEqual(dur_label('5:55:55'),21355)
        self.assertEqual(duration_unit('22:22'),'MINS')
        self.assertEqual(duration_unit('11:11:11'),'HOURS')
        for bad in ('11:77','22:','-1:11','1:70:01'):
            with self.assertRaises(ValueError): dur_label(bad)
    def test_generic_metadata_contrast(self):
        # Worst-case all 360 possible sampled hues; metadata stays at least 4.5:1.
        for hue in range(360):
            self.assertGreaterEqual(contrast(hsv_tint(hue,.22,.65),PANEL),4.5)
            self.assertGreaterEqual(contrast(hsv_tint(hue,.25,.68),PANEL),4.5)
            self.assertGreaterEqual(contrast(hsv_tint(hue,.18,.95),hsv_tint(hue,.60,.22)),4.5)
            self.assertGreaterEqual(contrast(hsv_tint(hue,.26,.87),hsv_tint(hue,.60,.22)),4.5)
    def test_dominant_hue_and_guard(self):
        a=Image.new('RGBA',(648,648),(40,129,210,255))
        ImageDraw.Draw(a).rectangle((0,0,99,647),fill=(250,125,15,255))
        hue,data=plate_hue(a)
        expected=colorsys.rgb_to_hsv(40/255,129/255,210/255)[0]*360
        self.assertLess(abs(hue-expected),3)
        self.assertGreater(data['dominant_neighborhood_weight_fraction'],.65)
        with self.assertRaisesRegex(ValueError,'not enough bright chromatic'):
            plate_hue(Image.new('RGBA',(648,648),(2,2,2,255)))
        b=Image.new('RGB',(W,H),PANEL)
        before=np.asarray(b).copy()
        font=ImageFont.truetype(BOLD,110)
        palette=dict(top=(230,243,255),mid=(176,217,255),bottom=(91,169,240),halo=(80,142,229),shadow=(21,47,80),highlight=(245,250,255))
        dimensional_text(b,(540,106),'Hz',font,palette)
        self.assertTrue(np.array_equal(before[:,614:],np.asarray(b)[:,614:]))
    @unittest.skipUnless(SOURCE.is_file(),"Provide SAND_NATIVE_528 for native source test")
    def test_mismatches_stop(self):
        for args,msg in [((528,528,'pure','22:23'),'display label mismatch'),((440,440,'pure','22:22'),'frequency mismatch'),((528,528,'binaural','22:22'),'not verified two distinct channels')]:
            l,r,mode,label=args
            with self.assertRaisesRegex(ValueError,msg): render(SOURCE,BASE/'BAD_V6.jpg',l,r,mode,'Solfeggio Study',label,display_evidence='studio')
        self.assertFalse((BASE/'BAD_V6.jpg').exists())
    def test_actual_v6_receipt_and_preserved_plate(self):
        f=PROOFS/'528Hz_Chakra_Tuning_Meditation_V6.json';old=PROOFS/'528Hz_Chakra_Tuning_Meditation.jpg'
        if not f.is_file() or not old.is_file(): self.skipTest('Provide SAND_COVER_PROOFS for native output proof')
        j=json.loads(f.read_text()); new=f.with_suffix('.jpg')
        self.assertEqual(j['cover_version'],'V6')
        self.assertEqual(j['actual_audio_mode'],'pure')
        self.assertEqual(j['source_hz_left_right'],[528,528])
        self.assertEqual(j['peak_hz_left_right'],[528,528])
        self.assertEqual(j['relative_channel_delta'],0)
        self.assertEqual(j['literal_title'],'Chakra Tuning Meditation')
        self.assertEqual(j['display_duration'],'22:22')
        self.assertEqual(j['duration_unit'],'MINS')
        self.assertEqual(j['encoded_seconds'],1341)
        self.assertEqual(sha_file(new),j['thumbnail_sha256'])
        self.assertGreaterEqual(min(j['metadata_contrast'].values()),4.5)
        self.assertTrue(190<j['matched_plate_hue']['modal_hue_deg']<220)
        self.assertGreater(j['matched_plate_hue']['dominant_neighborhood_weight_fraction'],.6)
        with Image.open(old) as a,Image.open(new) as b:
            self.assertEqual(b.size,(1280,720))
            self.assertTrue(np.array_equal(np.asarray(a)[:,632:],np.asarray(b)[:,632:]))
        with Image.open(f.with_name(f.stem+'_mobile.jpg')) as im: self.assertEqual(im.size,(320,180))
if __name__=='__main__': unittest.main()
