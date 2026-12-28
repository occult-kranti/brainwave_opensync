import zipfile,io,hashlib,json,math,subprocess as sp,os,sys,pathlib,time,threading
import numpy as np
from PIL import Image,ImageDraw
assert sys.argv[1:] in (['--preflight'],['--execute-bounded'])
PRE=sys.argv[1]=='--preflight'
P=pathlib.Path.cwd(); BASE=P.parent
FLOOR=round(5.5*2**30); START_FLOOR=FLOOR+850_000_000; DISK=15_470_000_000; MAX_GROWTH=64_000_000
def sha(p):return hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
def mem(): return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
def disk():
 v=os.statvfs(P);return v.f_bavail*v.f_frsize
assert (PRE and mem()>=FLOOR or not PRE and mem()>=START_FLOOR) and disk()>=DISK+MAX_GROWTH,('RESOURCE_HOLD',mem(),disk())
z=zipfile.ZipFile(BASE/'blue_drift_22_production/OpenSync_Native_Render_Handoff.zip')
assert sha(BASE/'blue_drift_22_production/OpenSync_Native_Render_Handoff.zip')=='8e5374d6fd714270fba54dafb37bad416a7ff1fe0e6a65716550cf16e992a2ac'
k=zipfile.ZipFile(io.BytesIO(z.read('long_delivery/row68/Third_Eye_2012_Native_Video_Source_And_Render_Kit.zip')))
painter=k.read('kit/painter_refined.mjs').decode()
assert hashlib.sha256(painter.encode()).hexdigest()=='18934a08decd206df75a8ac60500ca4ff96a5c32154242d5b1530dfd3f292e5f'
clock=k.read('kit/source_clock.py').decode()
ns={'__name__':'source_clock'};exec(compile(clock,'source_clock.py','exec'),ns)
# Unwrapped native logarithmic texture displacement: stable center and silhouette,
# geometric expansion of internal texture, no full frame scaling/crop/reset.
repl=[('z0=z[idx], l=v[idx]','z0=z[idx]-(s.travel||0)*F, l=v[idx]'),
('j*.61803398875+.047*t)%1','j*.61803398875+.047*t+(s.travel||0)*.35)%1'),
('z[i]+logR,a[i]','z[i]+logR-(type===11?(s.travel||0):0),a[i]'),
('i*.61803398875+t*.027)%1','i*.61803398875+t*.027+(s.travel||0)*.38)%1'),
('const span=phase*2.34+.036+.085*d','const span=(.036+.085*d)*Math.exp(Math.log(1+2.34/(.036+.085*d))*phase)'),
('random()+t*.075)%1,r=R*(.061+.18*d+1.99*u*u)','random()+t*.075+(s.travel||0)*.38)%1,r=R*(.061+.18*d)*Math.exp(Math.log(1+1.99/(.061+.18*d))*u)')]
for a,b in repl: assert painter.count(a)==1,(a,painter.count(a));painter=painter.replace(a,b)
# Center-only C1 radial coordinate remap. Same native shader, full outer geometry
# and source phases; no extra layer or overlaid central glow.
center_edits=[
 ('const hole=(.065+.31*depth)*(1+.048*pulse),f=1024/(R*ratio*dpr);','const hole=(.065+.31*depth)*(1+.048*pulse),smallHole=.44*hole,blendEnd=.55,f=1024/(R*ratio*dpr);'),
 ('const r=j/1024,delta=r-hole;','const r=j/1024,blend=Math.max(0,Math.min(1,(r-smallHole)/(blendEnd-smallHole))),fade=blend*blend*(3-2*blend),virtualR=r+(hole-smallHole)*(1-fade),delta=virtualR-hole;'),
 ('rim[j]=1.1/(1+delta*delta*16000)+.16/(1+delta*delta*730);','rim[j]=(.68+.32*fade)*(1.1/(1+delta*delta*16000)+.16/(1+delta*delta*730));'),
 ('if(idx<=hole*1024||idx>=N)','if(idx<=smallHole*1024||idx>=N)'),
 ('ctx.arc(0,0,hole*R+1/(ratio*dpr),0,TAU);','ctx.arc(0,0,smallHole*R+1/(ratio*dpr),0,TAU);')]
for a,b in center_edits: assert painter.count(a)==1,(a,painter.count(a));painter=painter.replace(a,b)

assert hashlib.sha256(painter.encode()).hexdigest()=='71fe9a04a8c2a3499a0d9cde5454fe988fdfc006edf9ab46c3af5b6b2521f289'
(P/'painter_zoom.mjs').write_text(painter)
(P/'three-native-r160.mjs').write_bytes(k.read('kit/three-native-r160.mjs'))
bkit=zipfile.ZipFile(io.BytesIO(z.read('long_delivery/row56/Crown_Blue_Drift_2012_Exact_Native_Source_And_Approved_Bright_Render_Prep.zip')))
bright=bkit.read('kit/render_crown_blue_solo.mjs').decode()
grade=bright[bright.index('const smooth='):bright.index('/** Original golden spiral')]
spiral=bright[bright.index('function makeSpiral'):bright.index('function res()')]
js="""import {createRequire} from 'node:module';import fs from 'node:fs';import {once} from 'node:events';
import {PI,TAU,PHI,buildGrade,drawPortalCloud,paintVisions,drawHollowCoil} from './painter_zoom.mjs';
const req=createRequire(import.meta.url),{createCanvas,ImageData}=req('@napi-rs/canvas'),sharp=req('sharp');sharp.concurrency(1);sharp.cache(false);
const spec=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),kind=spec.kind,gradeId=spec.grade,gain=28,OW=spec.width,OH=spec.height,W=OW*1.5,H=OH*1.5,R=Math.min(W,H)*.46,grade=buildGrade(gradeId,.0);
const canvas=createCanvas(W,H),g=canvas.getContext('2d'),final=createCanvas(OW,OH),ctx=final.getContext('2d'),spiralLayer=createCanvas(OW,OH),sc=spiralLayer.getContext('2d');
drawHollowCoil.perf={budget:430000,n:18,t:0};
"""+grade+spiral+"""
for(const p of spec.phases){
 const ph=TAU*p.cycles, dph=2*ph;
 const s={t:4.4+.32*Math.sin(dph)+.045*Math.sin(dph*2+.6),angle:.27*Math.sin(dph)+.045*Math.sin(dph*2+.4),power:.41+.025*Math.cos(dph-.4),depth:.60+.023*Math.cos(ph),distortion:.13,glow:.26+.024*Math.sin(dph),color:.66,zoom:4.9+.08*Math.sin(ph),hue:0,low:0,mid:0,high:0,pulse:.055,lift:0,chakraPalette:true,grade,travel:p.travel};
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='#020104';g.fillRect(0,0,W,H);g.translate(W/2,H/2);
 if(kind!==9)drawPortalCloud(g,kind,s,R,620000);paintVisions(g,kind,s,R);
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='rgba(0,0,0,.14)';g.fillRect(0,0,W,H);
 const vg=g.createRadialGradient(W/2,H/2,Math.min(W,H)*.21,W/2,H/2,Math.hypot(W,H)*.59);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(.72,'rgba(0,0,0,.17)');vg.addColorStop(1,'rgba(0,0,0,.57)');g.fillStyle=vg;g.fillRect(0,0,W,H);
 let rgba=g.getImageData(0,0,W,H).data;
 let rgb=await sharp(Buffer.from(rgba.buffer,rgba.byteOffset,rgba.byteLength),{raw:{width:W,height:H,channels:4}}).removeAlpha().resize(OW,OH,{kernel:'lanczos3'}).raw().toBuffer();
 let out;
 if(kind===11){const gr=gradeRgb(rgb);if(gr.fraction255>0.0001)throw Error('grade gamut');out=gr.data}
 else {out=new Uint8ClampedArray(OW*OH*4);for(let i=0,j=0;i<rgb.length;i+=3,j+=4){out[j]=rgb[i];out[j+1]=rgb[i+1];out[j+2]=rgb[i+2];out[j+3]=255}}
 ctx.resetTransform();ctx.putImageData(new ImageData(out,OW,OH),0,0);const sp=makeSpiral(dph);ctx.globalAlpha=.1;ctx.drawImage(spiralLayer,0,0);ctx.globalAlpha=1;
 const f=ctx.getImageData(0,0,OW,OH).data;
 const result=await sharp(Buffer.from(f.buffer,f.byteOffset,f.byteLength),{raw:{width:OW,height:OH,channels:4}}).removeAlpha().raw().toBuffer();
 if(!process.stdout.write(result))await once(process.stdout,'drain');
 if(global.gc)global.gc();
}
"""
(P/'render_zoom.mjs').write_text(js);sp.run(['node','--check',str(P/'render_zoom.mjs')],check=True)
specs=[('Hollow_Coil_V2_Solar_Gold',9,11,'sand33/levitation-wavelength-ascent_native_360s_48k24.flac','3fe034cde033d90d2efd4182806f8329915b67860d0afd6b8db1311dbb8fdabf',[225.,225.],'pure tone',2)]
D=43;START=24;FS=48000;K=172
env=dict(os.environ,UV_THREADPOOL_SIZE='1',VIPS_CONCURRENCY='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
receipts=[]
for name,kind,gradeid,source,expected,lr,mode,gain in specs:
 src=BASE/source;assert sha(src)==expected
 raw=sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(START),'-i',str(src),'-t',str(D),'-map','0:a:0','-f','s32le','-'])
 a=np.frombuffer(raw,'<i4').reshape(-1,2).astype(np.float64)/2147483648
 assert len(a)==D*FS
 N=4*FS;fq=np.fft.rfftfreq(N,1/FS);peaks=fq[np.argmax(abs(np.fft.rfft(a[:N]*np.hanning(N)[:,None],axis=0)),axis=0)].tolist();assert np.allclose(peaks,lr,atol=.01)
 assert np.array_equal(a[:,0],a[:,1])
 rate=ns['measured_rate']({'actual_mode':mode,'measured_peaks_hz':peaks,'frequency':peaks[0]})
 rms=np.sqrt(np.mean(a.reshape(K,FS//4,2)**2,axis=(1,2)));rms/=rms.max();cycles=np.r_[0,np.cumsum(rate*.25*(.9+.1*rms))];phases=[{'cycles':float(x),'travel':float(x*gain)} for x in cycles]
 assert phases[-1]['travel']<1.5 and all(y['travel']>x['travel'] for x,y in zip(phases,phases[1:]))
 for fmt,w,h in [('Short_Portrait',720,1280)]:
  assert (PRE and mem()>=FLOOR or not PRE and mem()>=START_FLOOR) and disk()>=DISK+MAX_GROWTH,('RESOURCE_HOLD',mem(),disk())
  stem='145_Wavelength_Ascent_Gold_Hollow_Coil_44s';spec=P/(stem+'.json');spec.write_text(json.dumps({'kind':kind,'grade':gradeid,'width':w,'height':h,'phases':phases}))
  from PIL import ImageFont
  f=lambda v:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',v)
  top=Image.new('RGBA',(1080,1920));d=ImageDraw.Draw(top);accent=(255,220,137,255);gold=(255,222,154,255);white=(237,245,255,255)
  d.rounded_rectangle((105,190,975,438),radius=28,fill=(2,8,17,185),outline=(150,110,45,160),width=2)
  d.text((540,255),'225 Hz',font=f(94),anchor='mm',fill=accent)
  d.text((540,355),'225 Hz BOTH CHANNELS',font=f(37),anchor='mm',fill=white)
  d.text((540,406),'WAVELENGTH ASCENT · PURE TONE',font=f(32),anchor='mm',fill=gold)
  d.text((540,1510),'HOLLOW COIL V2',font=f(48),anchor='mm',fill=accent,stroke_width=2,stroke_fill=(2,9,20,255))
  d.text((540,1660),'BINURAL BEATS ASTRAL MEDITATION',font=f(30),anchor='mm',fill=white,stroke_width=1,stroke_fill=(2,9,20,255))
  mid=Image.new('RGBA',(1080,1920));d=ImageDraw.Draw(mid);d.rounded_rectangle((74,828,1006,1080),radius=30,fill=(2,8,18,188),outline=(160,120,50,120),width=2)
  size=90
  while d.textlength('STOP SCROLLING',font=f(size))>864:size-=1
  d.text((540,912),'STOP SCROLLING',font=f(size),anchor='mm',fill=gold,stroke_width=2,stroke_fill=(1,6,12,255));d.text((540,1005),'44s · ASTRAL PORTAL MEDITATION',font=f(36),anchor='mm',fill=white,stroke_width=1,stroke_fill=(1,6,12,255))
  assert not np.any((np.asarray(top.getchannel('A'))>0)&(np.asarray(mid.getchannel('A'))>0))
  overlay=P/'opening_combined.png';Image.alpha_composite(top,mid).resize((w,h),Image.Resampling.LANCZOS).save(overlay);del top,mid,d
  native=[float(fq[np.argmax(abs(np.fft.rfft(a[j*FS:(j+4)*FS,0]*np.hanning(N))))]) for j in (0,10,20,30,39)]
  assert native==[225.]*5
  pre={'status':'SOURCE_ONLY_HOLD_RESOURCE' if PRE else 'RENDER_ADMITTED','source_sha256':expected,'native_pcm_sha256':hashlib.sha256(raw).hexdigest(),'source_excerpt':[START,START+D],'native_peaks_hz':native,'exact_source_equal_channels':True,'stereo_pairs':len(a),'visual_family':'Hollow Coil V2, Solar Gold grade11','phase_cycles':cycles[-1],'travel_log':phases[-1]['travel'],'decorative_motion_multiplier':2,'text_fade':[2,6],'actual_seconds':D,'intended_badge':44,'growth_cap_bytes':MAX_GROWTH,'start_floor':START_FLOOR,'live_floor':FLOOR,'disk_floor':DISK,'renderer_sha':sha(P/'painter_zoom.mjs'),'native_render_adapter_sha':sha(P/'render_zoom.mjs'),'source_only':PRE}
  (P/'Bounded_Production_Preflight.json').write_text(json.dumps(pre,indent=2)+'\n');print(json.dumps(pre),flush=True)
  if PRE:sys.exit(0)
  out=P/(stem+'.mp4');partial=P/(stem+'.partial.mp4');assert not out.exists() and not partial.exists()
  fc='[0:v]framerate=fps=24:interp_start=0:interp_end=255:scene=100,format=rgba[b];[2:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(24*TB),fade=t=out:st=2:d=4:alpha=1[o];[b][o]overlay=0:0:format=auto,format=yuv420p[v]'
  # Fresh 4-keyframe native renderer processes feed ONE continuous encoder.
  # This preserves cross-boundary interpolation, global overlay time, AAC state.
  # Authorize the new path only after exact pixel and final MP4 canaries.
  import bounded_keyframe_test as bk, select
  proof=json.loads((P/'Bounded_Mux_Equivalence_Receipt.json').read_text());assert proof['stage']=='TINY_2S_EQUIVALENCE_PASS' and proof['identical_mp4_bytes'] is True
  assert bk.spec==json.loads(spec.read_text()) and len(bk.spec['phases'])==173
  ff=sp.Popen(['ffmpeg','-v','error','-nostdin','-filter_complex_threads','1','-filter_threads','1','-threads','1','-thread_queue_size','2','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','4','-i','pipe:0','-ss',str(START),'-i',str(src),'-threads','1','-framerate','24','-i',str(overlay),'-filter_complex',fc,'-map','[v]','-map','1:a','-frames:v',str(D*24),'-t',str(D),'-c:v','libx264','-threads','1','-preset','veryfast','-crf','19','-maxrate','8M','-bufsize','16M','-c:a','aac','-aac_pns','0','-b:a','320k','-movflags','+faststart','-n',str(partial)],stdin=sp.PIPE,stderr=sp.PIPE,env=env)
  fd=ff.stdin.fileno();os.set_blocking(fd,False);ledger=[];stats={'min_mem':mem(),'peak_ffmpeg_rss':0,'last_write':time.monotonic()}
  def sink(chunk):
   b=memoryview(chunk)
   while b:
    m,d=bk.guard();stats['min_mem']=min(stats['min_mem'],m);stats['peak_ffmpeg_rss']=max(stats['peak_ffmpeg_rss'],bk.rss(ff.pid));assert ff.poll() is None
    if time.monotonic()-stats['last_write']>15:raise TimeoutError('uninterrupted encoder pipe stalled')
    if select.select([],[fd],[],.2)[1]:
     wrote=os.write(fd,b);b=b[wrote:];stats['last_write']=time.monotonic()
  try:
   for j in range(0,len(bk.spec['phases']),4):
    q=bk.run(list(range(j,min(j+4,len(bk.spec['phases'])))),f'production_{j:03d}',sink);ledger.append(q)
    tmp=P/'Bounded_Production_Keyframe_Receipts.partial.json';tmp.write_text(json.dumps(ledger,indent=2)+'\n');tmp.replace(P/'Bounded_Production_Keyframe_Receipts.json')
    print('BOUNDED_KEYFRAMES',min(j+4,173),173,'available',bk.mem(),'node_rss',q['peak_node_rss_bytes'],flush=True)
   ff.stdin.close();assert ff.wait(timeout=45)==0,ff.stderr.read();assert sum(len(x['indices']) for x in ledger)==173
  finally:
   if ff.poll() is None:ff.kill();ff.wait(timeout=5)
  mmin=min(stats['min_mem'],*[x['minimum_system_available'] for x in ledger])
  assert mmin>=FLOOR and partial.stat().st_size<MAX_GROWTH
  pr=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(partial)]));v,u=pr['streams']
  assert (v['width'],v['height'],v['nb_frames'],float(v['duration']))==(w,h,str(D*24),float(D)) and u['channels']==2 and u['sample_rate']=='48000' and float(u['duration'])==D and int(u['duration_ts'])==D*FS
  d=sp.check_output(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(partial),'-map','0:v','-f','framemd5','-']).decode()
  hashes=[q.split(',')[-1].strip() for q in d.splitlines() if q and not q.startswith('#')];assert len(hashes)==D*24 and len(set(hashes))>D*22
  b=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','1','-i',str(partial),'-map','0:a','-t',str(D),'-f','f32le','-']),'<f4').reshape(-1,2);assert len(b)==len(a)
  corr=[float(np.corrcoef(a[:,i],b[:,i])[0,1]) for i in (0,1)];assert min(corr)>.999
  pks=fq[np.argmax(abs(np.fft.rfft(b[:N]*np.hanning(N)[:,None],axis=0)),axis=0)].tolist();assert np.allclose(pks,lr,atol=.01)
  def frame(sec):
   return Image.open(io.BytesIO(sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(sec),'-i',str(partial),'-frames:v','1','-f','image2pipe','-vcodec','png','-']))).convert('RGB')
  # Actual decoded contact; no clip-end claim, monotonic trajectory continues beyond sample.
  sizes=(180,320) if fmt.startswith('Short') else (320,180)
  sheet=Image.new('RGB',(sizes[0]*4,sizes[1]+24),'#090b18');dr=ImageDraw.Draw(sheet);frames=[]
  for j,sec in enumerate((2,5,6.5,42.75)):
   im=frame(sec).resize(sizes,Image.Resampling.LANCZOS);sheet.paste(im,(j*sizes[0],0));dr.text((j*sizes[0]+4,sizes[1]+5),f'{sec:g}s',fill='white');frames.append(np.asarray(im,dtype=np.float32))
  contact=P/(stem+'_Contact.jpg');sheet.save(contact,quality=94)
  changes=[float(np.mean(np.abs(y-x))) for x,y in zip(frames,frames[1:])];assert min(changes)>.1
  pk=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts,duration','-of','json',str(partial)]))['packets'];from fractions import Fraction
  tick=int(Fraction(1,24)/Fraction(v['time_base']));assert sorted(int(x['pts']) for x in pk)==list(range(0,D*24*tick,tick)) and all(int(x['duration'])==tick for x in pk)
  cover=P/(stem+'_Actual_2s_Cover.jpg');frame(2).save(cover,quality=95);assert np.array_equal(b[:,0],b[:,1]);partial.rename(out)
  receipt={'variant':name,'format':fmt,'source_sha256':expected,'native_source_excerpt_s':[START,START+D],'source_pcm24_container_sha256':hashlib.sha256(raw).hexdigest(),'source_peaks_hz':peaks,'decoded_peaks_hz':pks,'source_to_aac_correlation':corr,'encoded_codec':'AAC, no gain, taper, synthesis or new vocals','native_clock_rate_cycles_per_s':rate,'decorative_motion_multiplier':2,'travel_lognatural':[0,phases[-1]['travel']],'equivalent_radial_expansion':math.exp(phases[-1]['travel']),'zoom_law':'unwrapped source phase travel in native logarithmic field; individual dust lifetimes feather at wrap, no hard frame/reset; no arbitrary crop','actual_duration_s':D,'intended_display_s':44,'actual_cover':cover.name,'actual_cover_sha256':sha(cover),'fade_complete_s':6,'resolution':[w,h],'fps':24,'frames':D*24,'distinct_decoded_frames':len(set(hashes)),'actual_contact':contact.name,'actual_frame_mean_abs_change':changes,'minimum_available_bytes':mmin,'max_node_rss_bytes':max(x['peak_node_rss_bytes'] for x in ledger),'max_ffmpeg_rss_bytes':stats['peak_ffmpeg_rss'],'exact_native_keyframes':173,'bounded_chunk_size':4,'continuous_interpolation_audio_encoder':True,'prior_exact_2s_canary':proof['baseline']['video_sha256'],'video_sha256':sha(out),'video_bytes':out.stat().st_size,'native_painter_original_sha256':'18934a08decd206df75a8ac60500ca4ff96a5c32154242d5b1530dfd3f292e5f','modified_painter_sha256':sha(P/'painter_zoom.mjs'),'scope':'continuous within sample; finite clip not exact endpoint loop; long extension needs separate wrap/large-clock proof','center_delta':'C1 radial remap only within .55R; native aperture radius .44 of prior; inner rim reduced .68 to 1, outer source shader unchanged'}
  receipts.append(receipt);(P/'QA.json').write_text(json.dumps(receipts,indent=2)+'\n');print(json.dumps(receipt),flush=True)
