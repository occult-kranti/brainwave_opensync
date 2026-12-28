#!/usr/bin/env python3
"""Actual-frame, landscape cover renderer. No generated geometry, audio, or movie rendering."""
import argparse, colorsys, hashlib, json, os, re, subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import numpy as np

W,H=1280,720
BOLD=os.environ.get('SAND_FONT_BOLD','/usr/share/fonts/truetype/artifacts/lato/Lato_700Bold.ttf')
REG=os.environ.get('SAND_FONT_REGULAR','/usr/share/fonts/truetype/artifacts/lato/Lato_400Regular.ttf')
def sha_file(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''): h.update(block)
    return h.hexdigest()
def cmd(args): return subprocess.check_output(args,stderr=subprocess.PIPE)
def probe(p): return json.loads(cmd(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(p)]))
def dur_label(s):
    if not re.fullmatch(r'\d{1,2}:\d{2}(?::\d{2})?',s): raise ValueError('duration format M:SS or H:MM:SS')
    v=[int(t) for t in s.split(':')]
    if any(t>=60 for t in v[1:]): raise ValueError('minutes/seconds component out of range')
    return sum(i*60**(len(v)-j-1) for j,i in enumerate(v))
def duration_unit(label):
    dur_label(label)
    return 'HOURS' if label.count(':')==2 else 'MINS'
def measured_audio(p,at,expected_l,expected_r,mode):
    raw=cmd(['ffmpeg','-v','error','-threads','1','-ss',str(at),'-i',str(p),'-t','10','-map','0:a:0','-f','f32le','-acodec','pcm_f32le','pipe:1'])
    x=np.frombuffer(raw,dtype='<f4').reshape(-1,2).astype(np.float64)
    if len(x)!=480000: raise ValueError('10s stable 48k stereo proof required')
    y=np.abs(np.fft.rfft(x*np.hanning(len(x))[:,None],axis=0)); y[0,:]=0
    freqs=np.argmax(y,axis=0)*48000/len(x)
    if not np.allclose(freqs,[expected_l,expected_r],atol=.101): raise ValueError('channel frequency mismatch: '+str(freqs))
    rms=np.sqrt(np.mean(x*x,axis=0)); err=float(np.sqrt(np.mean((x[:,0]-x[:,1])**2))/max(rms))
    if mode=='pure' and (expected_l!=expected_r or err>.003): raise ValueError('not verified equal channel')
    if mode=='binaural' and (abs(expected_r-expected_l)<.2 or err<.01): raise ValueError('not verified two distinct channels')
    return {'peak_hz_left_right':freqs.tolist(),'stereo_rate_hz':48000,'sample_pairs':len(x),'relative_channel_delta':err,'peak_dbfs':float(20*np.log10(np.max(np.abs(x))))}
def extract(p,t):
    content=cmd(['ffmpeg','-v','error','-threads','1','-ss',str(t),'-i',str(p),'-frames:v','1','-an','-c:v','png','-threads','1','-f','image2pipe','pipe:1'])
    return Image.open(BytesIO(content)).convert('RGB'),hashlib.sha256(content).hexdigest()
def font_fit(draw, text, maxw, start, low, bold=True):
    for size in range(start,low-1,-1):
        f=ImageFont.truetype(BOLD if bold else REG,size)
        if draw.textlength(text,font=f)<=maxw: return f
    raise ValueError('text cannot fit: '+text)
def fmt(f): return f'{f:g}'
def plate_cut(im):
    w,h=im.size; side=round(h*.925)
    if w<h or side>w: raise ValueError('centered landscape sand plate expected')
    crop=(round((w-side)/2),round((h-side)/2),round((w+side)/2),round((h+side)/2))
    im=im.crop(crop).resize((648,648),Image.Resampling.LANCZOS)
    a=np.asarray(im).astype('float32')/255
    # One scalar gain per RGB pixel preserves relative channel colors. Dark backdrop fades;
    # native fine-grain pixels brighten without inventing grain or artificial geometry.
    l=np.max(a,axis=2)
    target=np.clip((np.maximum(l-.018,0)/.982)**.69*1.18,0,.96)
    gain=target/np.maximum(l,1e-7)
    graded=np.clip(a*gain[:,:,None],0,1)
    yy,xx=np.ogrid[:648,:648]; radius=np.hypot(xx-323.5,yy-323.5)
    alpha=np.clip((316-radius)/5,0,1)
    rgba=np.dstack((graded,alpha)).astype('float32')
    return Image.fromarray((rgba*255+.5).astype('uint8'),'RGBA'),crop
# Text-only static dimensional treatment. Source plate pixels/grade are unchanged.
PANEL=(8,11,19)
def hsv_tint(h,s,v):
    return tuple(int(round(x*255)) for x in colorsys.hsv_to_rgb(h/360,s,v))
def plate_hue(plate):
    """Sample the brighter saturated actual plate grains; choose a weighted modal hue.
    Both colors remain in original plate; only text harmonizes with dominant hue.
    """
    rgb=np.asarray(plate.convert('RGB').convert('HSV'),dtype=float)
    alpha=np.asarray(plate)[:,:,3]
    h,s,v=rgb[:,:,0]*360/255,rgb[:,:,1]/255,rgb[:,:,2]/255
    selected=(alpha>=250)&(s>.25)&(v>.18)
    if int(selected.sum())<1000: raise ValueError('not enough bright chromatic native grain pixels')
    hs=h[selected]; weights=v[selected]**.85*s[selected]
    hist,_=np.histogram(hs,bins=36,range=(0,360),weights=weights)
    # Smooth hue histogram circularly to avoid bin-edge sensitivity.
    smooth=np.roll(hist,1)+2*hist+np.roll(hist,-1)
    center=(int(np.argmax(smooth))*10+5)%360
    dist=np.abs((hs-center+180)%360-180)
    near=dist<=22
    angle=np.deg2rad(hs[near])
    mean=float(np.rad2deg(np.arctan2(np.sum(weights[near]*np.sin(angle)),np.sum(weights[near]*np.cos(angle))))%360)
    return mean,{'method':'weighted modal hue of bright actual chromatic grains','sampled_grain_pixels':int(selected.sum()),'modal_hue_deg':mean,'histogram_bin_center_deg':center,'dominant_neighborhood_weight_fraction':float(weights[near].sum()/weights.sum())}
def luminance(rgb):
    channels=np.asarray(rgb,dtype=float)/255.0
    linear=np.where(channels<=.04045,channels/12.92,((channels+.055)/1.055)**2.4)
    return float(linear@[.2126,.7152,.0722])
def contrast(fg,bg):
    x,y=sorted([luminance(fg),luminance(bg)])
    return (y+.05)/(x+.05)
def masked_fill(bg,mask,color,opacity=1.0):
    if opacity!=1: mask=mask.point(lambda n:round(n*opacity))
    bg.paste(color,(0,0,bg.width,bg.height),mask)
def dimensional_text(bg,xy,value,font,palette,style='hz'):
    """Soft text halo, directional extrusion, vertical fill and top-edge specular.
    All effects are clipped to a left-column mask, never enter the source plate.
    """
    mask=Image.new('L',bg.size)
    d=ImageDraw.Draw(mask); d.text(xy,value,font=font,fill=255,anchor='lt')
    bounds=mask.getbbox()
    if not bounds: raise ValueError('empty text mask')
    # Source-plate left edge is x=621; leave an 8-pixel guard.
    safe=Image.new('L',bg.size); ImageDraw.Draw(safe).rectangle((0,0,613,H),fill=255)
    def safe_mask(m): return ImageChops.multiply(m,safe)
    if style=='hz':
        far,near,depth=13,4,6; glow_op=(.36,.28)
        rim_op=.53
    else:
        far,near,depth=7,2,3; glow_op=(.27,.22)
        rim_op=.40
    for radius,op in zip((far,near),glow_op):
        masked_fill(bg,safe_mask(mask.filter(ImageFilter.GaussianBlur(radius))),palette['halo'],op)
    # Extrusion constructed only from translated glyph masks, no new artwork.
    for dy in range(depth,0,-1):
        layer=Image.new('L',bg.size)
        layer.paste(mask,(max(1,dy//2),dy))
        masked_fill(bg,safe_mask(layer),palette['shadow'],.95)
    # Narrow gradient follows the glyph height (top highlighted, middle luminous, bottom saturated).
    y0,y1=bounds[1],bounds[3]
    stops=[(0,palette['top']),(.34,palette['mid']),(1,palette['bottom'])]
    gradient=np.zeros((H,1,3),dtype=np.uint8)
    for y in range(H):
        q=float(np.clip((y-y0)/max(1,y1-y0-1),0,1))
        ix=0 if q<=stops[1][0] else 1
        a,A=stops[ix]; b,B=stops[ix+1]
        t=(q-a)/(b-a); gradient[y,0]=np.asarray(A)*(1-t)+np.asarray(B)*t+.5
    grad=Image.fromarray(gradient,'RGB').resize(bg.size,Image.Resampling.NEAREST)
    bg.paste(grad,(0,0),safe_mask(mask))
    shifted=Image.new('L',bg.size); shifted.paste(mask,(0,2 if style=='hz' else 1))
    rim=ImageChops.subtract(mask,shifted)
    masked_fill(bg,safe_mask(rim),palette['highlight'],rim_op)
    return {'bounds':list(bounds),'style':style,'halo_radius_px':far,'depth_px':depth,'frequency_or_title_gradient':stops}

def composition(plate,hue):
    """One continuous dark canvas. Shift the actual plate left and feather only its
    text-facing edge, so the source may remain visible behind the typography."""
    yy,xx=np.ogrid[:H,:W]
    t=np.clip((xx-300)/780,0,1); ease=t*t*(3-2*t)
    low=np.array((8,11,19),dtype=float); high=np.array((7,9,17),dtype=float)
    a=np.broadcast_to(low+(high-low)*ease[:,:,None],(H,W,3)).copy()
    # Very subtle atmosphere in the original dominant grain hue; continuous in 2D.
    halo=np.exp(-(((xx-865)/490)**2+((yy-360)/430)**2))
    a+=halo[:,:,None]*np.asarray(hsv_tint(hue,.65,.035),dtype=float)
    bg=Image.fromarray(np.uint8(np.clip(a+.5,0,255)),'RGB')
    # The source grain plate remains a single unaltered crop. Feather its left
    # ~110 px with a cosine ramp; no panel, rectangle, hard boundary or duplicate.
    x0,y0=544,36
    p=np.asarray(plate).copy()
    u=np.clip((np.arange(p.shape[1])+x0-540)/180,0,1)
    feather=.5-.5*np.cos(np.pi*u)
    p[:,:,3]=np.uint8(p[:,:,3].astype(float)*feather[None,:]+.5)
    original=np.asarray(plate,dtype=float)
    energy=(original[:,:,:3].max(2)*original[:,:,3]/255)
    mask=Image.fromarray(p,'RGBA')
    bg.paste(mask,(x0,y0),mask)
    return bg,{'plate_origin':[x0,y0],'feather_x':[540,720],
        'plate_alpha_unmodified_x_from':720,'synthetic_panel':False,
        'brightness_weighted_source_retention':float((energy*feather[None,:]).sum()/energy.sum()),
        'unchanged_plate_weight_fraction':float(energy[:,176:].sum()/energy.sum()),
        'seam_mean_rgb_delta_top20':float(np.abs(np.asarray(bg,dtype=int)[:20,628]-np.asarray(bg,dtype=int)[:20,627]).mean())}

def local_contrast(color,bg,box):
    a=np.asarray(bg.crop(box),dtype=float)/255.
    linear=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
    lum=linear@[.2126,.7152,.0722]
    # Conservative 99th percentile; report max as well. The actual copy does not
    # overlap the brightest sand on these measured bounds.
    q=float(np.quantile(lum,.99)); m=float(lum.max()); fg=luminance(color)
    return {'p99':(fg+.05)/(q+.05),'worst':(fg+.05)/(m+.05)}
def adjacent_layout(draw,freq,label):
    unit=duration_unit(label)
    pill_font=font_fit(draw,label,160,39,28)
    unit_font=ImageFont.truetype(BOLD,23)
    width=max(round(draw.textlength(label,font=pill_font)),round(draw.textlength(unit,font=unit_font)),140)+24
    x=613-width
    hz_font=font_fit(draw,freq,x-48-24,148,64)
    return {'x':x,'width':width,'hz_font':hz_font,'pill_font':pill_font,'unit_font':unit_font,'unit':unit}
def render(src, out, left, right, mode, preset, label, at=12., display_evidence='plan', creator_no_ads_evidence=None):
    if mode not in ('pure','binaural') or left<=0 or right<=0: raise ValueError('supported mode and positive frequency required')
    p=probe(src); audio=next(s for s in p['streams'] if s['codec_type']=='audio')
    if (audio.get('channels'),audio.get('sample_rate'))!=(2,'48000'): raise ValueError('source not 48k stereo')
    enc=float(p['format']['duration']); shown=dur_label(label)
    if abs(enc-shown)>.055 and not (.945<=shown-enc<=1.055 and display_evidence in ('plan','studio')): raise ValueError('display label mismatch')
    proof=measured_audio(src,at,left,right,mode)
    frame,frame_sha=extract(src,at); plate,crop=plate_cut(frame)
    hue,hue_proof=plate_hue(plate)
    bg,composition_proof=composition(plate,hue)
    backdrop=bg.copy()
    d=ImageDraw.Draw(bg)
    tint=lambda s,v:hsv_tint(hue,s,v)
    hz_palette={'top':tint(.10,1),'mid':tint(.31,1),'bottom':tint(.62,.94),'halo':tint(.61,.90),'shadow':tint(.74,.31),'highlight':tint(.04,1)}
    chakra_palette={'top':tint(.14,.98),'mid':tint(.32,.93),'bottom':tint(.51,.83),'halo':tint(.55,.76),'shadow':tint(.74,.27),'highlight':tint(.07,1)}
    METADATA=tint(.22,.65); PRESET=tint(.25,.68); DURATION=tint(.18,.95); BADGE_BG=tint(.60,.22); UNIT=tint(.26,.87)
    accent_line=tint(.53,.66); badge_outline=tint(.46,.84)
    y=46; maxw=562
    d.text((52,y),'DENSE SAND CYMATICS',font=font_fit(d,'DENSE SAND CYMATICS',maxw,29,26),fill=METADATA,anchor='lt')
    freq=f'{fmt(left)} Hz' if mode=='pure' else f'{fmt(abs(right-left))} Hz'
    layout=adjacent_layout(d,freq,label)
    hz_font=layout['hz_font']
    depth_metrics=[dimensional_text(bg,(48,106),freq,hz_font,hz_palette,'hz')]
    d=ImageDraw.Draw(bg)
    badge_x=layout['x']; badge_width=layout['width']
    unit=layout['unit']; f=layout['pill_font']; unit_font=layout['unit_font']
    badge_bbox=[badge_x,112,badge_x+badge_width,194]
    d.rounded_rectangle(badge_bbox,radius=28,fill=BADGE_BG,outline=badge_outline,width=3)
    d.text((badge_x+badge_width/2,122),label,font=f,fill=DURATION,anchor='mt')
    d.text((badge_x+badge_width/2,164),unit,font=unit_font,fill=UNIT,anchor='mt')
    ads_bbox=None
    if creator_no_ads_evidence:
        ads_bbox=[badge_x,205,badge_x+badge_width,246]
        ads_font=font_fit(d,'NO ADS ADDED',badge_width-14,23,16)
        d.rounded_rectangle(ads_bbox,radius=17,fill=tint(.48,.17),outline=tint(.38,.68),width=2)
        d.text((badge_x+badge_width/2,218),'NO ADS ADDED',font=ads_font,fill=DURATION,anchor='mt')
    d.rectangle((52,270,170,274),fill=accent_line)
    heading=['Chakra Tuning','Meditation']
    for i,line in enumerate(heading):
        depth_metrics.append(dimensional_text(bg,(52,300+58*i),line,font_fit(d,line,maxw,53,45),chakra_palette,'chakra'))
    d=ImageDraw.Draw(bg)
    d.text((52,434),preset.upper(),font=font_fit(d,preset.upper(),maxw,33,26),fill=PRESET,anchor='lt')
    detail='Pure tone • equal-channel stereo' if mode=='pure' else 'Binaural difference • stereo'
    d.text((52,481),detail,font=font_fit(d,detail,maxw,32,26,False),fill=METADATA,anchor='lt')
    lr=f'L {fmt(left)} Hz    /    R {fmt(right)} Hz'
    d.text((52,527),lr,font=font_fit(d,lr,maxw,34,28),fill=METADATA,anchor='lt')
    d.text((52,628),'MODELED SAND',font=font_fit(d,'MODELED SAND',maxw,24,18),fill=METADATA,anchor='lt')
    metrics={}
    for key,value,color,y,start,low,bold in [('secondary','DENSE SAND CYMATICS',METADATA,46,29,26,True),('preset',preset.upper(),PRESET,434,33,26,True),('detail',detail,METADATA,481,32,26,False),('left_right',lr,METADATA,527,34,28,True)]:
        font=font_fit(d,value,maxw,start,low,bold)
        box=d.textbbox((52,y),value,font=font,anchor='lt')
        metrics[key]=local_contrast(color,backdrop,box)
    contrast_metrics={'secondary_on_panel':min(v['worst'] for v in metrics.values()),'preset_on_panel':metrics['preset']['p99'],'duration_on_badge':contrast(DURATION,BADGE_BG),'duration_unit_on_badge':contrast(UNIT,BADGE_BG)}
    if min(contrast_metrics.values())<4.5: raise ValueError('small text contrast failed '+str(contrast_metrics)+' '+str(metrics))
    bg.save(out,'JPEG',quality=96,subsampling=0,optimize=True)
    proof.update({'cover_version':'V8','composition':composition_proof,'backdrop_contrast':metrics,'static_text_depth':depth_metrics,'metadata_contrast':contrast_metrics,'matched_plate_hue':hue_proof,'accent_line_rgb':accent_line,'metadata_rgb':METADATA,'source':str(src),'source_sha256':sha_file(src),'frame_sha256':frame_sha,'frame_at_s':at,'encoded_seconds':enc,'display_duration':label,'display_evidence':display_evidence,'actual_audio_mode':mode,'preset':preset,'plate_crop':list(crop),'thumbnail_sha256':sha_file(out),'thumbnail_dimensions':[W,H],'frequency_text':freq,'literal_title':'Chakra Tuning Meditation','audio_detail':detail,'left_right_print':lr,'source_hz_left_right':[left,right],'duration_unit':unit,'duration_badge_bbox':badge_bbox,'no_ads_added_badge_bbox':ads_bbox,'creator_no_ads_evidence':creator_no_ads_evidence,'platform_ads_guarantee':False})
    out.with_suffix('.json').write_text(json.dumps(proof,indent=2)+'\n')
    bg.resize((320,180),Image.Resampling.LANCZOS).save(out.with_name(out.stem+'_mobile.jpg'),'JPEG',quality=94,subsampling=0)
    return proof
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path);parser.add_argument('out',type=Path);parser.add_argument('--left',type=float,required=True);parser.add_argument('--right',type=float,required=True);parser.add_argument('--mode',choices=['pure','binaural'],required=True);parser.add_argument('--preset',required=True);parser.add_argument('--display',required=True);parser.add_argument('--frame-at',type=float,default=12);parser.add_argument('--display-evidence',choices=['plan','studio'],default='plan'); parser.add_argument('--creator-no-ads-evidence',help='Explicit creator no-inserted-ad attestation; omit badge if absent, never guarantees platform ads')
    a=parser.parse_args()
    print(json.dumps(render(a.source,a.out,a.left,a.right,a.mode,a.preset,a.display,a.frame_at,a.display_evidence,a.creator_no_ads_evidence),indent=2))
