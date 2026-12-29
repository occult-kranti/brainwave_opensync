import tempfile, unittest, json
from pathlib import Path
from dataclasses import replace
from PIL import Image
from long_cover import Spec, write, verify, file_sha
FONTS="/usr/share/fonts/truetype/artifacts/inter"
class Gate(unittest.TestCase):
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
 def test_wrong_font(self):
  f=self.p/"fonts";f.mkdir();(f/"Inter_700Bold.ttf").write_bytes(b"fake");(f/"Inter_400Regular.ttf").write_bytes(b"fake")
  with self.assertRaises(ValueError):verify(self.frame,self.s,f,self.cover,self.mobile,self.receipt,"RIGHT")
if __name__=="__main__":unittest.main()
