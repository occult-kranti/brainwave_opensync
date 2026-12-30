import io,unittest
from dataclasses import replace
from PIL import Image,ImageDraw
import numpy as np
import long_cover as base
import opposite_theme as m
FONTS='/usr/share/fonts/truetype/artifacts/inter'
def context(tags=(),last=None,mode='Pure tone',verified=True):
    return m.Context(tuple(tags),mode,verified,'synthetic-independent-proof',last,last is None)
def spec(side='LEFT',frame=None):
    im=Image.new('RGB',(1280,720),'#071718') if frame is None else frame
    raw=io.BytesIO();im.save(raw,format='PNG');b=raw.getvalue()
    return base.Spec('288 Hz','ALIAS PROXY','BRAIN RESET','22:22','ASCEND','EQUAL-CHANNEL PURE TONE',
       side,'#9EF5DC','#72DCC2','#071718',base.hash_bytes(b),'a'*64,12,
       edition_id='synthetic-edition',schedule_slot='synthetic-slot'),b
class Tests(unittest.TestCase):
    def test_all_twelve_exact_searches_safe_mapping(self):
        self.assertEqual(len(m.PHRASES),12)
        rows={p[1]:p[2] for p in m.PHRASES}
        self.assertEqual(rows['astral healing meditation'],'ASTRAL MEDITATION')
        self.assertEqual(rows['brainwave entrainment music'],'BRAINWAVE LISTENING')
        self.assertEqual(rows['relaxing tunnel sensory visual therapy'],'RELAXING TUNNEL VISUALS')
        for k in ('beyond meditation and ling astrology','lead meditation session','biodecoding meditation'):
            self.assertIsNone(rows[k])
    def test_rotation_only_relevant_distinct_actual_public(self):
        tags=('astral-meditation','native-spiral')
        a=m.select_theme(context(tags))
        b=m.select_theme(context(tags,a['key']))
        c=m.select_theme(context(tags,b['key']))
        self.assertEqual((a['key'],b['key'],c['key']),('astral','spiral','astral'))
        with self.assertRaisesRegex(ValueError,'no distinct'):m.select_theme(context(('astral-meditation',),'astral'))
    def test_theming_and_native_audio_truthful(self):
        self.assertEqual(m.select_theme(context(('jeremiel-themed',)))['key'],'jeremiel')
        self.assertEqual(m.select_theme(context(('arcturian-themed',)))['key'],'arcturian')
        self.assertEqual(m.select_theme(context(('violet-meditation',)))['key'],'violet')
        for mode,verified in [('Pure tone',True),('Binaural',False)]:
            with self.assertRaisesRegex(ValueError,'no distinct'):m.select_theme(context(('brainwave-listening',),mode=mode,verified=verified))
        self.assertEqual(m.select_theme(context(('brainwave-listening',),mode='Binaural'))['key'],'brainwave')
        with self.assertRaisesRegex(ValueError,'unrecognized'):m.select_theme(context(('biodecoding-miracle',)))
        with self.assertRaisesRegex(ValueError,'last-Public'):m.select_theme(replace(context(('astral-meditation',)),verified_empty_history=False))
    def test_opposite_layout_both_sides_exact_nontext_pixels(self):
        for side in ('LEFT','RIGHT'):
            s,_=spec(side);im=Image.new('RGB',(1280,720),s.background)
            selected=m.select_theme(context(('astral-meditation',)))
            out,r=m.place_theme(im,s,selected,FONTS,[])
            self.assertNotEqual(r['side'],side)
            x0,y0,x1,y1=r['exclusive_roi']
            a,b=np.asarray(im),np.asarray(out);outside=np.ones((720,1280),bool);outside[y0:y1,x0:x1]=False
            self.assertTrue(np.array_equal(a[outside],b[outside]))
            self.assertGreaterEqual(r['mobile_bounds'][3]-r['mobile_bounds'][1],9)
            self.assertGreaterEqual(r['contrast_p5'],4.5)
    def test_art_collision_and_overlapping_label_hold(self):
        s,_=spec('LEFT')
        bright=Image.new('RGB',(1280,720),s.background);ImageDraw.Draw(bright).rectangle((680,0,1279,719),fill='#f77524')
        theme=m.select_theme(context(('astral-meditation',)))
        with self.assertRaisesRegex(ValueError,'visually quiet'):m.place_theme(bright,s,theme,FONTS,[])
        dark=Image.new('RGB',(1280,720),s.background)
        with self.assertRaisesRegex(ValueError,'visually quiet'):m.place_theme(dark,s,theme,FONTS,[{'bounds':[680,0,1279,719]}])
    def test_source_wrapped_render_reproducible_and_canonical_unchanged(self):
        s,b=spec('LEFT')
        canonical0,preview0,q0=base.render(b,s,FONTS)
        final,preview,r=m.render(b,s,FONTS,context(('astral-meditation',)))
        final2,preview2,r2=m.render(b,s,FONTS,context(('astral-meditation',)))
        self.assertEqual((final,preview,r),(final2,preview2,r2))
        self.assertEqual(r['base_receipt'],q0)
        self.assertEqual(base.render(b,s,FONTS),(canonical0,preview0,q0))
        self.assertEqual(Image.open(io.BytesIO(final)).format,'PNG')
        self.assertEqual(Image.open(io.BytesIO(preview)).size,(320,180))
        self.assertEqual(base.file_sha(base.__file__),m.BASE_SHA)
        self.assertLess(len(final),2_000_000)
        self.assertTrue(r['no_title_change'])
    def test_dark_local_shade_and_sparse_bright_art_safety(self):
        s,_=spec('LEFT')
        theme=m.select_theme(context(('astral-meditation',)))
        dark=Image.new('RGB',(1280,720),'#010203')
        out,r=m.place_theme(dark,s,theme,FONTS,[])
        self.assertLess(r['darkness_p95'],.008)
        self.assertGreaterEqual(r['contrast_p5'],4.5)
        bright=dark.copy();ImageDraw.Draw(bright).rectangle((680,0,1279,719),fill='#afafaf')
        with self.assertRaisesRegex(ValueError,'visually quiet'):m.place_theme(bright,s,theme,FONTS,[])
if __name__=='__main__':unittest.main()
