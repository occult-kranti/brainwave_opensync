#!/usr/bin/env python3
"""Source-locked portrait excerpt canaries; no publication and no implicit full renders."""
from pathlib import Path
import argparse, hashlib, json, subprocess as sp, sys, time, shutil, re, math
from fractions import Fraction
import numpy as np
from PIL import Image,ImageDraw,ImageFont

P=Path(__file__).resolve().parent
SZ=(1080,1920); FPS=24; SR=48000
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def run(args): return sp.check_output(args)
def sha(path): return hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
def probe(path): return json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
def streams(p):
 j=probe(p);v=next(x for x in j['streams'] if x['codec_type']=='video');a=next(x for x in j['streams'] if x['codec_type']=='audio')
 return v,a
def validate(plan):
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,80}',plan['id']): raise ValueError('invalid artifact slug')
 src=Path(plan['source']); start=int(plan['source_start_s']);d=int(plan['short_target_s'])
 if d not in (71,142): raise ValueError('approved duration only 71 or 142 sec')
 if plan['family'] not in ('ascend_full_bleed','mandelbrot_full_bleed'): raise ValueError('non full-bleed family requires native portrait; never clip finite disc/door')
 if plan.get('text_free_after_s',None) is None or start<plan['text_free_after_s']: raise ValueError('source opening text unsafe')
 if not (plan['stationary_stage_s'][0]<=start and start+d<=plan['stationary_stage_s'][1]): raise ValueError('stage boundary or source frequency label mismatch')
 if not plan.get('expected_source_sha256') or sha(src)!=plan['expected_source_sha256']: raise ValueError('source integrity mismatch')
 v,a=streams(src)
 if start+d>float(v['duration']): raise ValueError('insufficient source coverage')
 if (v['width'],v['height']) != (1920,1080) or Fraction(v['r_frame_rate'])!=FPS: raise ValueError('unsupported source raster/fps')
 if v.get('sample_aspect_ratio','1:1') not in ('1:1','0:1','N/A'): raise ValueError('non-square pixels')
 if any(int(x.get('rotation',0))!=0 for x in v.get('side_data_list',[])):raise ValueError('unexpected rotation; never auto-transpose')
 if int(a['sample_rate'])!=SR or a['channels']!=2: raise ValueError('not native stereo48k')
 if abs(float(v.get('start_time',0)))>1e-6 or abs(float(a.get('start_time',0)))>1e-6: raise ValueError('mixed source start timestamps')
 if not plan.get('source_rights_verified') or not plan.get('manual_contact_review_required'):raise ValueError('source or visual QA missing')
 # Width nearest even 9:16; no distortion greater than 0.1%.
 w=round(1080*9/16/2)*2; x=((1920-w)//4)*2
 if abs((w/1080)/(9/16)-1)>.001:raise ValueError('aspect drift')
 if shutil.disk_usage(P).free<18_000_000_000:raise ValueError('disk reserve floor')
 return src,start,d,(w,1080,x,0)
def overlay(plan,out):
 im=Image.new('RGBA',SZ);d=ImageDraw.Draw(im)
 accent=tuple(plan['accent']); title=plan['frequency_title']; preset=plan['preset_title']; detail=plan['frequency_detail']; dur=f"{plan['short_target_s']//60}:{plan['short_target_s']%60:02d}"
 def put(y,t,size,bold=False,fill=(244,244,249,255),maxw=858):
  for px in range(size,25,-1):
   font=ImageFont.truetype(BOLD if bold else FONT,px)
   if d.textbbox((0,0),t,font=font)[2]<=maxw: break
  else: raise ValueError('label too long')
  d.text((540,y),t,font=font,anchor='mm',fill=fill,stroke_width=0)
 # Leave outer 8% margin and platform CTA margin; keep actual focal center visible.
 d.rounded_rectangle((70,130,1010,420),radius=34,fill=(7,10,21,220),outline=(*accent,160),width=2)
 put(204,title,70,True,(*accent,255));put(305,preset,42,True);put(370,detail,35)
 d.rounded_rectangle((112,868,968,1038),radius=28,fill=(7,10,21,218));put(920,f'{dur} — STOP SCROLLING',55,True);put(985,plan['hook'],40,True,(*accent,255))
 d.rounded_rectangle((100,1488,980,1710),radius=32,fill=(7,10,21,218));put(1553,'BINURAL BEATS',52,True,(*accent,255));put(1616,'ASTRAL MEDITATION',47,True);put(1672,f'{dur} · STEREO HEADPHONES',32)
 im.save(out)
def audio_pcm(path,offset,seconds):
 cmd=['ffmpeg','-v','error','-nostdin','-threads','1','-ss',str(offset),'-i',str(path),'-t',str(seconds),'-map','0:a:0','-c:a','pcm_f32le','-f','f32le','-']
 return np.frombuffer(run(cmd),'<f4').reshape(-1,2)
def route(plan,receipt,comparison):
 # Never equate a short canary estimate with a proven full-render benefit.
 # Existing publication identity, stage and visual approval remain independent.
 if plan['family'] not in ('ascend_full_bleed','mandelbrot_full_bleed'):return 'NATIVE_REQUIRED_FINITE_GEOMETRY'
 if not comparison or comparison.get('inventory_status')!='NOT_DUPLICATE_VERIFIED':return 'HOLD_INVENTORY'
 if comparison.get('source_sha256')!=plan.get('expected_source_sha256'):return 'HOLD_SOURCE'
 if comparison.get('source_start_s')!=plan['source_start_s'] or comparison.get('short_target_s')!=plan['short_target_s']:return 'HOLD_WINDOW'
 if not comparison.get('visual_review_pass') or not comparison.get('native_quality_equivalence_pass'):return 'NATIVE_QUALITY_REQUIRED'
 if not comparison.get('comparable_native_wall_seconds') or not comparison.get('same_workload_and_hardware'):return 'HOLD_SPEED_COMPARISON'
 if not receipt.get('full_canary_decode') or receipt.get('source_sha256')!=plan.get('expected_source_sha256'):return 'HOLD_CANARY'
 if not 5<=receipt.get('seconds',0)<=10 or not math.isfinite(receipt.get('encode_wall_seconds',float('nan'))) or receipt['encode_wall_seconds']<=0:return 'HOLD_CANARY'
 if not math.isfinite(comparison['comparable_native_wall_seconds']) or comparison['comparable_native_wall_seconds']<=0:return 'HOLD_SPEED_COMPARISON'
 estimate=receipt['encode_wall_seconds']*plan['short_target_s']/receipt['seconds']
 if estimate>=.9*comparison['comparable_native_wall_seconds']:return 'NATIVE_NO_MATERIAL_SPEED_GAIN'
 return 'CROP_CANDIDATE_FULL_QA_REQUIRED'
def proof(plan,seconds,full=False,comparison=None):
 src,start,d,box=validate(plan)
 if full:
  prior=json.load(open(P/f"{plan['id']}_receipt.json"))
  if seconds!=d or route(plan,prior,comparison)!='CROP_CANDIDATE_FULL_QA_REQUIRED':raise ValueError('full encode route not authorized by dedup/quality/speed gate')
 else:
  if not (5<=seconds<=10):raise ValueError('bounded proof only; full encode must be separately authorized and quality reviewed')
 stem=plan['id']+('_full_candidate' if full else '_canary');out=P/f'{stem}.mp4';ov=P/f'{stem}_overlay.png';thumb=P/f'{stem}_actual_2s.png'
 if any(x.exists() for x in (out,ov,thumb)): raise ValueError('would overwrite proof')
 overlay(plan,ov)
 # Do not rotate: decode source-time window, retain both source audio channels.
 w,h,x,y=box
 vf=f"[0:v]crop={w}:{h}:{x}:{y},scale=1080:1920:flags=lanczos,setsar=1[m];[1:v]format=rgba,fade=t=out:st=4:d=6:alpha=1[t];[m][t]overlay=0:0:format=auto,format=yuv420p[v]"
 # Re-encoding audio is necessary for exact arbitrary cuts and endpoint taper; no new sounds or frequency change.
 af=f'afade=t=in:st=0:d=0.125,afade=t=out:st={seconds-.125}:d=0.125'
 cmd=['ffmpeg','-v','error','-nostdin','-n','-threads','1','-ss',str(start),'-i',str(src),'-loop','1','-framerate','24','-i',str(ov),'-filter_threads','1','-filter_complex_threads','1','-filter_complex',vf,'-map','[v]','-map','0:a:0','-af',af,'-c:v','libx264','-preset','veryfast','-crf','19','-threads','1','-maxrate','8M','-bufsize','16M','-g','120','-c:a','aac','-b:a','320k','-aac_coder','fast','-aac_pns','0','-t',str(seconds),'-movflags','+faststart',str(out)]
 t=time.perf_counter();sp.run(cmd,check=True);wall=time.perf_counter()-t
 v,a=streams(out)
 assert (v['width'],v['height'],v['codec_name'],v['pix_fmt'],int(v['nb_frames']))==(1080,1920,'h264','yuv420p',seconds*24)
 assert abs(float(v['duration'])-seconds)<1e-6 and abs(float(a['duration'])-seconds)<1e-6 and a['channels']==2 and a['sample_rate']==str(SR)
 assert abs(float(v['start_time']))<1e-6 and abs(float(a['start_time']))<1e-6
 xpcm=audio_pcm(src,start,seconds);ypcm=audio_pcm(out,0,seconds);logical=seconds*SR;assert xpcm.shape[0]>=logical and ypcm.shape[0]>=logical
 xpcm=xpcm[:logical];ypcm=ypcm[:logical];interior=slice(SR//2,-SR//2)
 cor=[float(np.corrcoef(xpcm[interior,c],ypcm[interior,c])[0,1]) for c in (0,1)]
 if min(cor)<.999:raise ValueError('stereo source audio correlation failure')
 sig=ypcm[SR:5*SR];hz=[float(np.argmax(np.abs(np.fft.rfft(sig[:,c]*np.hanning(len(sig)))))*SR/len(sig)) for c in (0,1)]
 if max(abs(hz[i]-plan['lr_hz'][i]) for i in (0,1))>.3:raise ValueError('binaural frequency mismatch')
 peak=float(np.max(np.abs(ypcm)));assert peak<=.1
 assert np.max(np.abs(ypcm[:12]))<.002 and np.max(np.abs(ypcm[-12:]))<.002
 sp.run(['ffmpeg','-v','error','-nostdin','-threads','1','-xerror','-i',str(out),'-f','null','-'],check=True)
 sp.run(['ffmpeg','-v','error','-nostdin','-n','-threads','1','-ss','2','-i',str(out),'-frames:v','1','-threads','1',str(thumb)],check=True)
 # Independent frame index verifies that thumbnail is actual decoded output, not a reconstruction.
 accurate=run(['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(out),'-vf','select=eq(n\\,48)','-frames:v','1','-threads','1','-f','rawvideo','-pix_fmt','rgb24','-'])
 assert Image.open(thumb).convert('RGB').tobytes()==accurate
 q={'status':('FULL_CANDIDATE_QA_PENDING_RELEASE_REVIEW' if full else 'CANARY_TECHNICAL_PASS_MANUAL_GEOMETRY_REVIEW_REQUIRED'),'plan':plan,'source_sha256':sha(src),'seconds':seconds,'frames':seconds*24,'raster':[1080,1920],'source_crop':box,'horizontal_retention':w/1920,'source_detail_upscale':1920/1080,'encode_wall_seconds':wall,'bytes':out.stat().st_size,'output_sha256':sha(out),'actual_t2_cover':thumb.name,'actual_t2_cover_sha256':sha(thumb),'frame48_exact':True,'sample_pairs':logical,'output_decoded_samples':len(ypcm),'source_audio_interior_corr':cor,'frequency_hz':hz,'peak':peak,'audio_copy_claim':False,'audio_cut_with_125ms_endpoint_tapers':True,'full_canary_decode':True,'duration_rule':'71 or 142 seconds; platform display may round independently','overlay_hold_s':4,'overlay_fade_complete_s':10,'no_platform_action':True}
 (P/f"{plan['id']}{'_full' if full else ''}_receipt.json").write_text(json.dumps(q,indent=2));print(json.dumps(q,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('--seconds',type=int,default=10);p.add_argument('--full',action='store_true');p.add_argument('--comparison');p.add_argument('--route-only',action='store_true');a=p.parse_args();plan=json.load(open(a.plan));comparison=json.load(open(a.comparison)) if a.comparison else None
 if a.route_only:print(route(plan,json.load(open(P/f"{plan['id']}_receipt.json")),comparison))
 else:proof(plan,plan['short_target_s'] if a.full else a.seconds,a.full,comparison)
