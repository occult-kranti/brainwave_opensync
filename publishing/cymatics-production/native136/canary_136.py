import fast_color_136 as c
import numpy as np,json,time,pathlib,ctypes,zlib,subprocess as sp,hashlib,shutil
from PIL import Image
p=c.p;D=p.D;P=pathlib.Path.cwd();T=pathlib.Path('/tmp/dense136_canary');T.mkdir(exist_ok=True)
def guard(extra=0):
 assert shutil.disk_usage(P).free>=8_000_000_000 and int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024>=int(3.5*2**30)+extra
guard(250_000_000)
s=p.PeriodicState();samples=[]
for f in [0,71,359,719,720,1079,1439]:
 pos=s.positions(f);cache=c.geom(pos,f)
 for leg,u in [(0,0),(0,.25),(0,.5),(0,.75),(0,1),(1,.5),(1,1)]:
  a=np.asarray(p.render(pos,f,leg,u));b=np.asarray(c.comp(cache,f,leg,u));d=np.abs(a.astype('i2')-b.astype('i2'));crop=d[p.Y0:p.Y0+p.D,p.D0:p.D0+p.D];samples.append(dict(frame=f,leg=leg,u=u,plate_mae=float(crop.mean()),plate_p99=float(np.percentile(crop,99)),plate_max=int(crop.max())))
  if f==719 and leg==0 and u in [0,.5,1]:c.comp(cache,f,leg,u).save(P/f'preview_136_{u}.jpg',quality=95)
assert max(x['plate_mae'] for x in samples)<.2 and max(x['plate_p99'] for x in samples)<=2
assert np.array_equal(c.geom(s.positions(0),0),c.geom(s.positions(1440),1440))
# Actual 6 sec 24fps long clock at halfway through first leg (2012 / 4).
# Source geometry modulo 60s, exact same phase for all cached frames.
start=168;f0=(start%60)*24
cache=[];t=time.monotonic()
for i in range(f0,f0+144):
 guard();cache.append(zlib.compress(c.geom(s.positions(i),i).tobytes(),1))
cache_wall=time.monotonic()-t
lib=ctypes.CDLL(str(P/'fast_color_native.so')).compose;ptr=ctypes.c_void_p;lib.argtypes=[ptr,ptr,ptr,ptr,ctypes.c_int,ctypes.c_float,ptr,ptr]
R=np.ascontiguousarray(c.R,'f4');fill=np.ascontiguousarray(p.fill,'f4');out=np.zeros((D,D,3),'u1')
bg=p.bg.copy();bg.paste(p.brand,(0,0),p.brand);canvas=np.asarray(bg).copy();assert not np.asarray(p.brand)[p.Y0:p.Y0+D,p.D0:p.D0+D,3].any()
mp=T/'dense136_canary_6leg_6s.mp4';enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','22','-threads','1','-pix_fmt','yuv420p','-g','144','-keyint_min','144','-sc_threshold','0','-bf','0','-x264-params','open-gop=0','-movflags','+faststart','-n',str(mp)],stdin=sp.PIPE)
t=time.monotonic();h=set()
for i,z in enumerate(cache):
 if i%24==0:guard()
 b=np.frombuffer(zlib.decompress(z),'u1');leg,u=p.color_phase(start+i/24,2012,6,6)
 lib(b.ctypes.data,R.ctypes.data,fill.ctypes.data,out.ctypes.data,D*D,p.smoothstep(u),p.PALETTE[(leg+1)%2].ctypes.data,p.PALETTE[leg%2].ctypes.data)
 canvas[p.Y0:p.Y0+D,p.D0:p.D0+D]=out;bb=canvas.tobytes();h.add(hashlib.sha256(bb).hexdigest());enc.stdin.write(bb)
 if i==72:Image.fromarray(canvas).save(P/'136_actual_6leg_sourceclock_canary.jpg',quality=96)
enc.stdin.close();assert enc.wait()==0;wall=time.monotonic()-t
q=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(mp)]))['streams'][0];assert int(q['nb_frames'])==144 and float(q['duration'])==6 and len(h)==144
sp.run(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(mp),'-f','null','-'],check=True)
qa=dict(source_hz=[136.1,136.1],modal_details=p.DETAILS,approximation_max_plate_mae=max(x['plate_mae'] for x in samples),approximation_max_plate_p99=max(x['plate_p99'] for x in samples),exact_cache_closure=True,samples=samples,canary_source_time_start=start,canary_source_time_end=start+6,color_progress_start=p.color_phase(start,2012,6,6),color_progress_end=p.color_phase(start+6,2012,6,6),cache_144_bytes=sum(map(len,cache)),cache_wall_seconds=cache_wall,projected_cache_1440_bytes=sum(map(len,cache))*10,encode_wall_seconds=wall,frames=144,unique_raw_frames=144,video_bytes=mp.stat().st_size,video_sha256=p.sha(mp),full_decode=True,source_feeder_note='6s user-approved source sample-clock rhythm, 816.6 carrier cycles; 60s cache exactly 8166 carrier cycles, no false integer turn claim')
(P/'136_color_native_6leg_canary_QA.json').write_text(json.dumps(qa,indent=2));print(json.dumps({k:v for k,v in qa.items() if k!='samples'}),flush=True)
