#!/usr/bin/env python3
"""Actual-frame, landscape cover renderer. No generated geometry, audio, or movie rendering."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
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
def render(src, out, left, right, mode, preset, label, at=12., display_evidence='plan'):
    if mode not in ('pure','binaural') or left<=0 or right<=0: raise ValueError('supported mode and positive frequency required')
    p=probe(src); audio=next(s for s in p['streams'] if s['codec_type']=='audio')
    if (audio.get('channels'),audio.get('sample_rate'))!=(2,'48000'): raise ValueError('source not 48k stereo')
    enc=float(p['format']['duration']); shown=dur_label(label)
    if abs(enc-shown)>.055 and not (.945<=shown-enc<=1.055 and display_evidence in ('plan','studio')): raise ValueError('display label mismatch')
    proof=measured_audio(src,at,left,right,mode)
    frame,frame_sha=extract(src,at); plate,crop=plate_cut(frame)
    bg=Image.new('RGB',(W,H),(7,9,17)); d=ImageDraw.Draw(bg)
    # Subtle panel/background only; no extra patterns or synthetic sand.
    d.rectangle((0,0,628,H),fill=(8,11,19)); d.rectangle((628,0,629,H),fill=(25,35,45))
    bg.paste(plate,(621,36),plate)
    d=ImageDraw.Draw(bg); accent=(250,207,123); text=(244,247,251); secondary=(204,216,228)
    y=46; maxw=570
    d.text((52,y),'DENSE SAND CYMATICS',font=font_fit(d,'DENSE SAND CYMATICS',maxw,29,26),fill=accent,anchor='lt')
    freq=f'{fmt(left)} Hz' if mode=='pure' else f'{fmt(abs(right-left))} Hz'
    d.text((48,106),freq,font=font_fit(d,freq,maxw,159,100),fill=text,anchor='lt')
    d.rectangle((52,270,170,277),fill=accent)
    heading=['Chakra Tuning','Meditation']
    for i,line in enumerate(heading):
        d.text((52,300+58*i),line,font=font_fit(d,line,maxw,53,45),fill=text,anchor='lt')
    d.text((52,434),preset.upper(),font=font_fit(d,preset.upper(),maxw,33,26),fill=accent,anchor='lt')
    detail='Pure tone • equal-channel stereo' if mode=='pure' else 'Binaural difference • stereo'
    d.text((52,481),detail,font=font_fit(d,detail,maxw,32,26,False),fill=secondary,anchor='lt')
    lr=f'L {fmt(left)} Hz    /    R {fmt(right)} Hz'
    d.text((52,527),lr,font=font_fit(d,lr,maxw,34,28),fill=secondary,anchor='lt')
    f=font_fit(d,label,260,43,38)
    badge_width=int(d.textlength(label,font=f))+46
    d.rounded_rectangle((52,606,52+badge_width,671),radius=14,fill=(24,35,48),outline=accent,width=2)
    d.text((75,622),label,font=f,fill=text,anchor='lt')
    d.text((52+badge_width+20,628),'MODELED SAND',font=font_fit(d,'MODELED SAND',280,24,21),fill=secondary,anchor='lt')
    bg.save(out,'JPEG',quality=96,subsampling=0,optimize=True)
    proof.update({'source':str(src),'source_sha256':sha_file(src),'frame_sha256':frame_sha,'frame_at_s':at,'encoded_seconds':enc,'display_duration':label,'display_evidence':display_evidence,'actual_audio_mode':mode,'preset':preset,'plate_crop':list(crop),'thumbnail_sha256':sha_file(out),'thumbnail_dimensions':[W,H],'frequency_text':freq,'literal_title':'Chakra Tuning Meditation','audio_detail':detail,'left_right_print':lr,'source_hz_left_right':[left,right],'duration_badge_bbox':[52,606,52+badge_width,671]})
    out.with_suffix('.json').write_text(json.dumps(proof,indent=2)+'\n')
    bg.resize((320,180),Image.Resampling.LANCZOS).save(out.with_name(out.stem+'_mobile.jpg'),'JPEG',quality=94,subsampling=0)
    return proof
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path);parser.add_argument('out',type=Path);parser.add_argument('--left',type=float,required=True);parser.add_argument('--right',type=float,required=True);parser.add_argument('--mode',choices=['pure','binaural'],required=True);parser.add_argument('--preset',required=True);parser.add_argument('--display',required=True);parser.add_argument('--frame-at',type=float,default=12);parser.add_argument('--display-evidence',choices=['plan','studio'],default='plan')
    a=parser.parse_args()
    print(json.dumps(render(a.source,a.out,a.left,a.right,a.mode,a.preset,a.display,a.frame_at,a.display_evidence),indent=2))
