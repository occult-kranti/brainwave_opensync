"""Final bounded screen-scale contrast gate and actual 60s joint RGB closure."""
from preview_local_head import make
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent
metrics=[]
for style,W,H,D,f in [('short',720,1280,620,36),('short',720,1280,620,144),('long',1920,1080,960,36)]:
    _,_,_,m=make(style,W,H,D,f)
    assert 1.7<=m['core_luma_ratio']<=2.2
    assert m['full_image_mean_abs_luma_change']<.0002
    assert m['threshold_saturated_fraction_after']==m['threshold_saturated_fraction_before']==0
    assert m['native_saturation_after']<=m['native_saturation_before']+1e-6
    metrics.append(m)
_,a,_,_=make('long',1920,1080,960,0)
_,b,_,_=make('long',1920,1080,960,1440)
assert a.tobytes()==b.tobytes()
qa={'metrics':metrics,'exact_long_0s_60s_rgb_sha256':hashlib.sha256(a.tobytes()).hexdigest(),
    'full_rgb_0_60_exact':True,'no_video_or_audio_render':True}
(P/'Head_Thicker_Glow_Final_Native_QA.json').write_text(json.dumps(qa,indent=2)+'\n')
print('PASS final contrast and native full 60s raw RGB closure:',json.dumps(qa,indent=2))
