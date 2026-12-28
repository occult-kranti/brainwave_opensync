import pathlib,subprocess as sp,zipfile,io,hashlib,json,os,time,math,dataclasses,sys
import numpy as np
from PIL import Image,ImageDraw
from gate_geometry import fit,phase_rate
assert sys.argv[1:]==['--execute']
P=pathlib.Path.cwd();BASE=P.parent
H=lambda p:hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
def mem():return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
def disk():
 v=os.statvfs(P);return v.f_bavail*v.f_frsize
def guard():assert mem()>=4*1024**3 and disk()>=8_500_000_000,('start guard',mem(),disk())
guard()
handoff=BASE/'blue_drift_22_production/OpenSync_Native_Render_Handoff.zip'
assert H(handoff)=='8e5374d6fd714270fba54dafb37bad416a7ff1fe0e6a65716550cf16e992a2ac'
z=zipfile.ZipFile(handoff);k=zipfile.ZipFile(io.BytesIO(z.read('long_delivery/row68/Third_Eye_2012_Native_Video_Source_And_Render_Kit.zip')))
painter=k.read('kit/painter_refined.mjs');assert hashlib.sha256(painter).hexdigest()=='18934a08decd206df75a8ac60500ca4ff96a5c32154242d5b1530dfd3f292e5f'
(P/'painter_refined.mjs').write_bytes(painter);(P/'three-native-r160.mjs').write_bytes(k.read('kit/three-native-r160.mjs'))
clock=k.read('kit/source_clock.py').decode();ns={'__name__':'source_clock'};exec(compile(clock,'source_clock.py','exec'),ns)
catalog=BASE/'star_door_80_proof/AstralPortal_Native_202_PairedVisuals_RenderKit.zip';assert H(catalog)=='6913b26adfb87b1769bbf95c35ea7d50a6686e9bd9481cec90f1e04f2bc8bbcb'
rec=next(r for r in json.loads(zipfile.ZipFile(catalog).read('astral_recipes.json'))['presets'] if r.get('index')==12)
assert rec['id']=='relax-breath-pacer' and rec['layers'][0]['scene']==10 and rec['carrierHz']==[180] and rec['beatHz']==[.1]
src=BASE/'breath_pacer_22_production/relax-breath-pacer_native_900s_48k24.flac'
expected='691ff816cfceca346f05d3ad0f07e96bc5875bf128d1916ea0209f71b40a9d48';assert H(src)==expected
D=32;START=24;FS=48000
raw=sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(START),'-i',str(src),'-t',str(D),'-map','0:a:0','-f','s32le','-'])
a=np.frombuffer(raw,'<i4').reshape(-1,2).astype(np.float64)/2147483648;assert len(a)==D*FS
def phasefit(samples):
 N=FS//4;tt=np.arange(N)/FS;win=np.hanning(N);quad=np.exp(-2j*np.pi*180*tt)*win
 zz=np.einsum('bkc,k->bc',samples.reshape(-1,N,2),quad);times=(np.arange(len(zz))+.5)*N/FS;ph=np.unwrap(np.angle(zz),axis=0)
 out=[]
 for c in (0,1):
  slope,offset=np.polyfit(times,ph[:,c],1)
  out.append({'frequency_hz':float(180+slope/(2*np.pi)),'phase_rmse_rad':float(np.sqrt(np.mean((ph[:,c]-times*slope-offset)**2)))})
 return out
srcfit=phasefit(a);peaks=[r['frequency_hz'] for r in srcfit];assert np.allclose(peaks,[180,180.1],atol=.0001)
canonical=ns['measured_rate']({'actual_mode':'binaural','measured_peaks_hz':peaks,'frequency':peaks[1]-peaks[0]})
gate_rate,base_rate,safety=phase_rate(canonical)
rms=np.sqrt(np.mean(a.reshape(D*4,FS//4,2)**2,axis=(1,2)));rms/=rms.max();cycles=np.r_[0,np.cumsum(gate_rate*.25*(.9+.1*rms))]
cycles-=cycles[-1]/2
# Keep original scene and original renderer function, changing only camera fit.
# A single low-alpha original spiral from the previous approved native adapter.
bright=zipfile.ZipFile(io.BytesIO(z.read('long_delivery/row56/Crown_Blue_Drift_2012_Exact_Native_Source_And_Approved_Bright_Render_Prep.zip'))).read('kit/render_crown_blue_solo.mjs').decode()
spiral=bright[bright.index('function makeSpiral'):bright.index('function res()')]
js="""import {createRequire} from 'node:module';import fs from 'node:fs';import {once} from 'node:events';
import {PI,TAU,PHI,buildGrade,drawPortalCloud,paintVisions} from './painter_refined.mjs';
const req=createRequire(import.meta.url),{createCanvas}=req('@napi-rs/canvas'),sharp=req('sharp');sharp.concurrency(1);sharp.cache(false);
const spec=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),kind=10,OW=spec.width,OH=spec.height,W=OW*1.5,H=OH*1.5,grade=buildGrade(spec.grade,.0);
const out=createCanvas(W,H),g=out.getContext('2d'),final=createCanvas(OW,OH),ctx=final.getContext('2d'),spiralLayer=createCanvas(OW,OH),sc=spiralLayer.getContext('2d');
const smooth=(n)=>{n=Math.max(0,Math.min(1,n));return n*n*(3-2*n)};
"""+spiral+"""
for(const p of spec.phases){
 const ph=TAU*(((p.cycles%1)+1)%1),R=p.fit.radius*1.5;
 const s={t:4.4+.32*Math.sin(ph)+.045*Math.sin(ph*2+.6),angle:0,power:.41+.025*Math.cos(ph-.4),depth:.60,distortion:.13,glow:.26+.024*Math.sin(ph),color:.66,zoom:4.9+.08*Math.sin(ph),hue:0,low:0,mid:0,high:0,pulse:.055,lift:0,chakraPalette:true,grade};
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='#020104';g.fillRect(0,0,W,H);g.translate(p.fit.origin_x*1.5,p.fit.origin_y*1.5);
 drawPortalCloud(g,kind,s,R,620000);paintVisions(g,kind,s,R);
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='rgba(0,0,0,.14)';g.fillRect(0,0,W,H);
 const vg=g.createRadialGradient(W/2,H/2,Math.min(W,H)*.21,W/2,H/2,Math.hypot(W,H)*.59);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(.72,'rgba(0,0,0,.17)');vg.addColorStop(1,'rgba(0,0,0,.57)');g.fillStyle=vg;g.fillRect(0,0,W,H);
 const im=g.getImageData(0,0,W,H).data;
 const rgba=await sharp(Buffer.from(im.buffer,im.byteOffset,im.byteLength),{raw:{width:W,height:H,channels:4}}).resize(OW,OH,{kernel:'lanczos3'}).raw().toBuffer();
 const {ImageData}=req('@napi-rs/canvas');ctx.resetTransform();ctx.putImageData(new ImageData(new Uint8ClampedArray(rgba),OW,OH),0,0);
 makeSpiral(ph);ctx.globalAlpha=.1;ctx.drawImage(spiralLayer,0,0);ctx.globalAlpha=1;
 const f=ctx.getImageData(0,0,OW,OH).data;const pix=await sharp(Buffer.from(f.buffer,f.byteOffset,f.byteLength),{raw:{width:OW,height:OH,channels:4}}).removeAlpha().raw().toBuffer();
 if(!process.stdout.write(pix))await once(process.stdout,'drain');if(global.gc)global.gc();
}
"""
(P/'render_door.mjs').write_text(js);sp.run(['node','--check',str(P/'render_door.mjs')],check=True)
env=dict(os.environ,UV_THREADPOOL_SIZE='1',VIPS_CONCURRENCY='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
def spec_for(w,h,qs):return {'width':w,'height':h,'grade':12,'phases':[{'cycles':float(x),'fit':dataclasses.asdict(fit(w,h,float(x)))} for x in qs]}
def safe_run(node,ff=None):
 mmin=mem();t=time.monotonic();bad=False
 while node.poll() is None or (ff and ff.poll() is None):
  mmin=min(mmin,mem())
  if mmin<3*1024**3 or disk()<8_500_000_000 or time.monotonic()-t>360:
   bad=True;node.terminate()
   if ff and ff.poll() is None:ff.terminate()
   break
  time.sleep(.25)
  if int(time.monotonic()-t)%10==0:print('RENDER_HEARTBEAT',round(time.monotonic()-t,1),mem(),flush=True)
 nerr=node.communicate()[1];ferr=ff.communicate()[1] if ff else b''
 assert not bad and node.returncode==0 and (not ff or ff.returncode==0),(bad,nerr[-300:],ferr[-300:])
 return mmin
rows=[]
for fmt,w,h in [('Portrait',720,1280)]:
 guard();stem='012_Breath_Pacer_Star_Door_33s';spec=P/(stem+'.json');spec.write_text(json.dumps(spec_for(w,h,cycles),indent=2)+'\n')
 endpoint_sha='8c9dbb76147317077fda0c1b538b578327fe78c6c302fd8625cb4669721bf485';minseam=mem() # Previously independently certified by same native painter, not a fresh seam assertion.
 out=P/(stem+'.mp4');partial=P/(stem+'.partial.mp4')
 from PIL import ImageFont
 fontp='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
 f=lambda v:ImageFont.truetype(fontp,v)
 # Exact standardized 1080 design coordinates, scaled to native portrait.
 top=Image.new('RGBA',(1080,1920));d=ImageDraw.Draw(top)
 accent=(137,255,208,255);gold=(255,222,154,255);white=(237,245,255,255)
 d.rounded_rectangle((105,190,975,438),radius=28,fill=(2,8,17,185),outline=(61,160,110,160),width=2)
 freq='0.1 Hz';ffnt=f(94);d.text((540,255),freq,font=ffnt,anchor='mm',fill=accent)
 d.text((540,355),'180 / 180.1 Hz STEREO',font=f(37),anchor='mm',fill=white)
 d.text((540,406),'BREATH PACER · BINAURAL',font=f(34),anchor='mm',fill=gold)
 d.text((540,1510),'STAR DOOR PORTAL',font=f(48),anchor='mm',fill=accent,stroke_width=2,stroke_fill=(2,9,20,255))
 d.text((540,1660),'BINURAL BEATS ASTRAL MEDITATION',font=f(30),anchor='mm',fill=white,stroke_width=1,stroke_fill=(2,9,20,255))
 mid=Image.new('RGBA',(1080,1920));d=ImageDraw.Draw(mid)
 d.rounded_rectangle((74,828,1006,1080),radius=30,fill=(2,8,18,188),outline=(76,165,135,120),width=2)
 size=90
 while d.textlength('STOP SCROLLING',font=f(size))>864:size-=1
 d.text((540,912),'STOP SCROLLING',font=f(size),anchor='mm',fill=gold,stroke_width=2,stroke_fill=(1,6,12,255))
 d.text((540,1005),'33s · ASTRAL PORTAL MEDITATION',font=f(36),anchor='mm',fill=white,stroke_width=1,stroke_fill=(1,6,12,255))
 assert not np.any((np.asarray(top.getchannel('A'))>0)&(np.asarray(mid.getchannel('A'))>0))
 overlay=P/'opening_combined.png';Image.alpha_composite(top,mid).resize((w,h),Image.Resampling.LANCZOS).save(overlay)
 fc='[0:v]framerate=fps=24:interp_start=0:interp_end=255:scene=100,format=rgba[b];[2:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(24*TB),fade=t=out:st=2:d=4:alpha=1[o];[b][o]overlay=0:0:format=auto,format=yuv420p[v]'
 node=sp.Popen(['node','--expose-gc',str(P/'render_door.mjs'),str(spec)],stdout=sp.PIPE,stderr=sp.PIPE,env=env)
 ff=sp.Popen(['ffmpeg','-v','error','-nostdin','-filter_complex_threads','1','-filter_threads','1','-threads','1','-thread_queue_size','2','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','4','-i','pipe:0','-ss',str(START),'-i',str(src),'-threads','1','-framerate','24','-i',str(overlay),'-filter_complex',fc,'-map','[v]','-map','1:a','-frames:v',str(D*24),'-t',str(D),'-c:v','libx264','-threads','1','-preset','veryfast','-crf','19','-maxrate','8M','-bufsize','16M','-c:a','aac','-b:a','320k','-movflags','+faststart','-n',str(partial)],stdin=node.stdout,stderr=sp.PIPE,env=env)
 node.stdout.close();mmin=safe_run(node,ff)
 pr=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(partial)]));video,audio=pr['streams']
 assert (video['width'],video['height'],video['nb_frames'],float(video['duration']))==(w,h,str(D*24),float(D)) and audio['channels']==2 and float(audio['duration'])==float(D) and int(audio['duration_ts'])==D*FS
 dig=sp.check_output(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(partial),'-map','0:v','-f','framemd5','-']).decode();hashes=[l.split(',')[-1].strip() for l in dig.splitlines() if l and not l.startswith('#')];assert len(hashes)==D*24 and len(set(hashes))>D*20
 b=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','1','-i',str(partial),'-map','0:a','-t',str(D),'-f','f32le','-']),'<f4').reshape(-1,2);assert len(b)==len(a)
 corr=[float(np.corrcoef(a[:,i],b[:,i])[0,1]) for i in (0,1)];dfit=phasefit(b);assert min(corr)>.999 and np.allclose([r['frequency_hz'] for r in dfit],[180,180.1],atol=.002)
 def frame(t):return Image.open(io.BytesIO(sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(t),'-i',str(partial),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
 sz=(180,320) if fmt=='Portrait' else (320,180);sheet=Image.new('RGB',(4*sz[0],sz[1]+24),'#090b18');dr=ImageDraw.Draw(sheet)
 for i,t in enumerate((2,5,6.5,31.75)):
  sheet.paste(frame(t).resize(sz,Image.Resampling.LANCZOS),(i*sz[0],0));dr.text((i*sz[0]+4,sz[1]+5),f'{t:g}s',fill='white')
 contact=P/(stem+'_Contact.jpg');sheet.save(contact,quality=95)
 out_motion=sp.check_output(['ffmpeg','-v','error','-threads','1','-i',str(partial),'-map','0:v','-vf','scale=96:96:flags=area','-pix_fmt','rgb24','-f','rawvideo','-'])
 arr=np.frombuffer(out_motion,np.uint8).reshape(D*24,96,96,3).astype(np.float32);delta=np.mean(abs(np.diff(arr,axis=0)),axis=(1,2,3));ld=abs(np.diff(arr.mean(axis=(1,2,3))));assert delta.max()<25 and ld.max()<8
 cover=P/(stem+'_Actual_2s_Cover.jpg');frame(2).save(cover,quality=95)
 partial.rename(out)
 q={'format':fmt,'resolution':[w,h],'duration_s':D,'intended_display_s':33,'video_frames':D*24,'distinct_frames':len(set(hashes)),'native_painter_sha256':hashlib.sha256(painter).hexdigest(),'source_sha256':expected,'catalog_original_pair':'#12 relax-breath-pacer primary kind10 Star Door, user-inspired Emerald grade12 instead of Opal grade6','source_excerpt':[START,START+D],'source_pcm_sha256':hashlib.sha256(raw).hexdigest(),'source_phase_fit':srcfit,'decoded_phase_fit':dfit,'audio_correlation':corr,'base_source_clock_cps':canonical,'gate_visual_base_cps':base_rate,'gate_visual_rate_cps_2x':gate_rate,'safety_rate_scale':safety,'sample_not_exact_video_loop':True,'native_actual_endpoint_raw_sha256':endpoint_sha,'prior_native_actual_phase0_and1_byte_identical':True,'min_available_bytes':min(mmin,minseam),'max_adjacent_luma_step':float(ld.max()),'max_adjacent_spatial_step':float(delta.max()),'outer_geometry_max_size':dataclasses.asdict(fit(w,h,0)),'actual_contact':contact.name,'actual_cover':cover.name,'actual_cover_sha256':H(cover),'opening_text_faded_by_s':6,'video_sha256':H(out),'video_bytes':out.stat().st_size}
 rows.append(q);(P/'QA.json').write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(q),flush=True)
