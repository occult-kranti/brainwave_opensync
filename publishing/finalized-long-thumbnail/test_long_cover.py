import tempfile, unittest, json
from pathlib import Path
from dataclasses import replace
from PIL import Image, ImageDraw
from long_cover import Spec, write, verify, file_sha
FONTS="/usr/share/fonts/truetype/artifacts/inter"
class Gate(unittest.TestCase):
 def confirmed(self):
  return replace(self.s,creator_no_ads_for=(self.s.edition_id,self.s.source_video_sha256,self.s.schedule_slot))
 def test_no_claim_by_default(self):
  self.assertNotIn("NO ADS",self.receipt.read_text())
 def test_badge_all_sides_and_families(self):
  from long_cover import FAMILIES
  for side in ("LEFT","RIGHT"):
   for family in FAMILIES:
    s=replace(self.confirmed(),side=side,family=family)
    r=write(self.frame,s,FONTS,self.cover)
    badge=r["layout"][-1]
    self.assertEqual(badge["text"],"NO ADS ADDED")
    self.assertGreaterEqual(badge["contrast"],12)
    self.assertLess(badge["border"][2],1100)
    self.assertGreater(r["layout"][4]["font_px"],badge["font_px"])
    self.assertEqual(self.check(s,side)["status"],"PASS")
 def test_unconfirmed_badge_rejected(self):
  write(self.frame,self.confirmed(),FONTS,self.cover)
  with self.assertRaises(ValueError): self.check()
 def test_confirmation_bound_to_release(self):
  for kw in [dict(edition_id="other"),dict(schedule_slot="later"),dict(source_video_sha256="c"*64),dict(creator_no_ads_for=True)]:
   with self.assertRaises(ValueError):replace(self.confirmed(),**kw).validate()
 def test_no_free_text_badge(self):
  with self.assertRaises(ValueError): replace(self.confirmed(),preset="NO ADS ADDED").validate()
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name)
  self.frame=self.p/"frame.jpg";Image.new("RGB",(1280,720),"#224940").save(self.frame)
  self.s=Spec("0.5 Hz","Phase Drift","CHAKRA TUNING","11:11","ASCEND","EMERALD ASCEND · 240 / 240.5 Hz STEREO","RIGHT","#9EF5DC","#72DCC2","#071718",file_sha(self.frame),"a"*64,12,edition_id="synthetic-001",schedule_slot="test-002")
  self.cover=self.p/"cover.jpg";write(self.frame,self.s,FONTS,self.cover)
  self.mobile=self.cover.with_suffix(".mobile.jpg");self.receipt=self.cover.with_suffix(".receipt.json")
 def tearDown(self):self.t.cleanup()
 def check(self,s=None,side="RIGHT"):
  return verify(self.frame,s or self.s,FONTS,self.cover,self.mobile,self.receipt,side)
 def test_valid(self):self.assertEqual(self.check()["status"],"PASS")
 def test_wrong_side(self):
  with self.assertRaises(ValueError):self.check(side="LEFT")
 def test_stale_stop(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,theme="STOP SCROLLING"))
 def test_retired_blue(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,family="BLUE DRIFT"))
 def test_retired_overlay(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,layer_families=("BLUE DRIFT",)))
 def test_wrong_hz(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,hz="10 Hz"))
 def test_wrong_duration(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,duration="22:22"))
 def test_fake_receipt(self):
  j=json.loads(self.receipt.read_text());j["version"]="older";self.receipt.write_text(json.dumps(j))
  with self.assertRaises(ValueError):self.check()
 def test_changed_cover(self):
  Image.new("RGB",(1280,720),"#ffffff").save(self.cover)
  with self.assertRaises(ValueError):self.check()
 def test_changed_mobile(self):
  Image.new("RGB",(320,180),"#ffffff").save(self.mobile)
  with self.assertRaises(ValueError):self.check()
 def test_frame_mismatch(self):
  Image.new("RGB",(1280,720),"#ffffff").save(self.frame)
  with self.assertRaises(ValueError):self.check()
 def test_source_metadata_mismatch(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,source_video_sha256="b"*64))
 def test_wrong_edition(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,edition_id="different-edition"))
 def test_wrong_slot(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,schedule_slot="different-slot"))
 def test_no_ads(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,details="NO ADS"))
 def test_invisible_palette(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,accent=self.s.background))
 def test_bad_duration(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,duration="99:99"))
 def test_wrong_palette(self):
  with self.assertRaises(ValueError):self.check(replace(self.s,accent="#ff0000"))
 def test_left(self):
  s=replace(self.s,side="LEFT",family="SAND",theme="BRAIN RESET",hz="288 Hz",duration="22:22",preset="ALIAS PROXY",details="MODELED SAND · EQUAL-CHANNEL PURE TONE")
  write(self.frame,s,FONTS,self.cover);self.assertEqual(self.check(s,side="LEFT")["status"],"PASS")
 def test_sand_full_circle_both_sides(self):
  # Ring at the native nine-tenths safe height, verify all four quadrants.
  art=Image.new("RGB",(1280,720),"#080810");draw=ImageDraw.Draw(art)
  draw.ellipse((320,40,960,680),outline="#fa55ed",width=10);art.save(self.frame,quality=100,subsampling=0)
  for side,cx in (("RIGHT",330),("LEFT",950)):
   s=replace(self.s,side=side,family="SAND",theme="BRAIN RESET",hz="312 Hz",duration="11:11",preset="PHASE REFERENCE",details="MODELED SAND · EQUAL-CHANNEL PURE TONE",source_sha256=file_sha(self.frame))
   write(self.frame,s,FONTS,self.cover);self.assertEqual(self.check(s,side=side)["status"],"PASS")
   im=Image.open(self.cover).convert("RGB")
   for x,y in ((cx,84),(cx,636),(cx-276,360),(cx+276,360)):
    # Each expected ring quadrant remains saturated magenta after JPEG.
    pixels=[im.getpixel((i,j)) for i in range(x-5,x+6) for j in range(y-5,y+6)]
    self.assertTrue(any(r>180 and b>150 and g<120 for r,g,b in pixels),(side,x,y))
 def test_wrong_font(self):
  f=self.p/"fonts";f.mkdir();(f/"Inter_700Bold.ttf").write_bytes(b"fake");(f/"Inter_400Regular.ttf").write_bytes(b"fake")
  with self.assertRaises(ValueError):verify(self.frame,self.s,f,self.cover,self.mobile,self.receipt,"RIGHT")
if __name__=="__main__":unittest.main()
