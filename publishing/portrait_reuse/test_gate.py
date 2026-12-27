import unittest,copy,json
from pathlib import Path
from portrait_excerpt import validate,route
P=Path(__file__).resolve().parent
class Gate(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.p={'id':'synthetic','source':'does-not-exist.mp4','family':'ascend_full_bleed','source_start_s':24,'short_target_s':71,'text_free_after_s':12,'stationary_stage_s':[0,300],'expected_source_sha256':'a'*64}
  cls.r={'full_canary_decode':True,'source_sha256':'a'*64,'encode_wall_seconds':9.1,'seconds':10}
  cls.c={'inventory_status':'NOT_DUPLICATE_VERIFIED','source_sha256':cls.p['expected_source_sha256'],'source_start_s':24,'short_target_s':71,'visual_review_pass':True,'native_quality_equivalence_pass':True,'comparable_native_wall_seconds':200,'same_workload_and_hardware':True}
 def test_real_receipt_missing_inventory(self):self.assertEqual(route(self.p,self.r,None),'HOLD_INVENTORY')
 def test_duplicate(self):self.assertEqual(route(self.p,self.r,dict(self.c,inventory_status='ALREADY_PUBLIC')),'HOLD_INVENTORY')
 def test_wrong_source(self):self.assertEqual(route(self.p,self.r,dict(self.c,source_sha256='bad')),'HOLD_SOURCE')
 def test_wrong_window(self):self.assertEqual(route(self.p,self.r,dict(self.c,source_start_s=48)),'HOLD_WINDOW')
 def test_geometry_reject(self):self.assertEqual(route(dict(self.p,family='sand_disk'),self.r,self.c),'NATIVE_REQUIRED_FINITE_GEOMETRY')
 def test_quality_reject(self):self.assertEqual(route(self.p,self.r,dict(self.c,native_quality_equivalence_pass=False)),'NATIVE_QUALITY_REQUIRED')
 def test_no_comparable_benchmark(self):self.assertEqual(route(self.p,self.r,dict(self.c,same_workload_and_hardware=False)),'HOLD_SPEED_COMPARISON')
 def test_corrupt_canary(self):self.assertEqual(route(self.p,dict(self.r,source_sha256='different'),self.c),'HOLD_CANARY')
 def test_fast_native(self):self.assertEqual(route(self.p,self.r,dict(self.c,comparable_native_wall_seconds=60)),'NATIVE_NO_MATERIAL_SPEED_GAIN')
 def test_candidate_only(self):self.assertEqual(route(self.p,self.r,self.c),'CROP_CANDIDATE_FULL_QA_REQUIRED')
 def test_stage_boundary(self): 
  with self.assertRaisesRegex(ValueError,'stage boundary'):
   validate(dict(self.p,stationary_stage_s=[0,40]))
 def test_duration(self):
  with self.assertRaisesRegex(ValueError,'approved duration'):
   validate(dict(self.p,short_target_s=213))
 def test_baked_opening(self):
  with self.assertRaisesRegex(ValueError,'source opening text'):
   validate(dict(self.p,source_start_s=1))
 def test_invalid_slug(self):
  with self.assertRaisesRegex(ValueError,'artifact slug'):
   validate(dict(self.p,id='../escape'))
 def test_nonpositive_canary(self):self.assertEqual(route(self.p,dict(self.r,seconds=0),self.c),'HOLD_CANARY')
 def test_nan_comparison(self):self.assertEqual(route(self.p,self.r,dict(self.c,comparable_native_wall_seconds=float('nan'))),'HOLD_SPEED_COMPARISON')
if __name__=='__main__':unittest.main()
