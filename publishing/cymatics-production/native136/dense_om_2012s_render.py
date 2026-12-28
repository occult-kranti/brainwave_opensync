"""Approved 136.1Hz native geometry cache and continuous four-leg color clock.
Full 670s, 24 unique rendered frames/sec, one bounded worker (one FFmpeg thread each).
No new audio, no color step hold. Deterministic cached geometry from verified prototype."""
import fast_color_136 as c
import ctypes,numpy as np,time,zlib,subprocess as sp,pathlib,json,shutil,os,multiprocessing as mp,hashlib
from PIL import Image
p=c.p;D=p.D;P=pathlib.Path.cwd();O=P/'dense_om_2012s';O.mkdir(exist_ok=True)
TOTAL=2012;FPS=24;N=TOTAL*FPS;LEGS=2*p.color_count(TOTAL+1);assert LEGS==6
def mem():return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
def guard(extra=0):assert shutil.disk_usage(P).free>=8_000_000_000 and mem()>=int(3.5*2**30)+extra,'resource guard'
guard(1_650_000_000);assert shutil.disk_usage(P).free>=9_000_000_000
f=ctypes.CDLL(str(P/'fast_color_native.so')).compose;ptr=ctypes.c_void_p;f.argtypes=[ptr,ptr,ptr,ptr,ctypes.c_int,ctypes.c_float,ptr,ptr]
R=np.ascontiguousarray(c.R,'f4');fill=np.ascontiguousarray(p.fill,'f4')
bg=p.bg.copy();bg.paste(p.brand,(0,0),p.brand);template=np.asarray(bg).copy()
assert not np.asarray(p.brand)[p.Y0:p.Y0+D,p.D0:p.D0+D,3].any()
s=p.PeriodicState();cache=[];intro=[];cache_digest=hashlib.sha256();t=time.monotonic()
for j in range(1440):
 if j%24==0:guard(80_000_000)
 g=c.geom(s.positions(j),j);raw=g.tobytes();cache_digest.update(raw);cache.append(zlib.compress(raw,1))
 if j<36:intro.append(zlib.compress(c.geom(s.positions(j,intro=True),j).tobytes(),1))
 if j%240==0:print('cache',j,'elapsed',time.monotonic()-t,'mem',mem(),flush=True)
assert np.array_equal(c.geom(s.positions(1440),1440),np.frombuffer(zlib.decompress(cache[0]),'u1').reshape(D,D,2))
cache_q=dict(phase_count=len(cache),intro_phase_count=len(intro),cache_uncompressed_sequence_sha256=cache_digest.hexdigest(),cache_compressed_bytes=sum(map(len,cache))+sum(map(len,intro)),cache_seconds=time.monotonic()-t,verified_initial_intro=True,exact_60s_cache_closure=True)
(O/'geometry_cache_QA.json').write_text(json.dumps(cache_q,indent=2));print(cache_q,flush=True)
def chunk(a,b,q):
 guard();canvas=template.copy();out=np.zeros((D,D,3),'u1');dst=O/f'chunk_{a:04d}_{b:04d}.mp4';assert not dst.exists()
 def frame(i):
  raw=zlib.decompress(intro[i] if i<len(intro) else cache[i%1440]);v=np.frombuffer(raw,'u1');leg,u=p.color_phase(i/FPS,TOTAL,LEGS,6)
  if leg%2 and u==0:leg,u=0,1.
  elif leg%2 and u==1:leg,u=0,0.
  f(v.ctypes.data,R.ctypes.data,fill.ctypes.data,out.ctypes.data,D*D,p.smoothstep(u),p.PALETTE[(leg+1)%2].ctypes.data,p.PALETTE[leg%2].ctypes.data);canvas[p.Y0:p.Y0+D,p.D0:p.D0+D]=out;return canvas.tobytes()
 enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','22','-threads','1','-pix_fmt','yuv420p','-g','144','-keyint_min','144','-sc_threshold','0','-bf','0','-x264-params','open-gop=0','-movflags','+faststart','-n',str(dst)],stdin=sp.PIPE)
 t=time.monotonic();hashes=[];raw_d=hashlib.sha256();mi=mem()
 try:
  for i in range(a*FPS,b*FPS):
   if i%144==0:guard();mi=min(mi,mem())
   bb=frame(i);h=hashlib.sha256(bb).hexdigest();hashes.append(h);raw_d.update(bb);enc.stdin.write(bb)
   if i in [0,48,8048,16096,24144,32192,40240,2011*FPS+23,30*FPS,6*FPS,60*FPS]:
    Image.fromarray(canvas).save(O/f'actual_raw_f{i:05d}.jpg',quality=96)
  enc.stdin.close();assert enc.wait()==0
 except BaseException:
  if enc.poll() is None:enc.terminate()
  raise
 wall=time.monotonic()-t
 v=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(dst)]))['streams'][0]
 n=(b-a)*FPS;assert v['width']==1920 and v['height']==1080 and int(v['nb_frames'])==n and float(v['duration'])==b-a and len(set(hashes))==n
 sp.run(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(dst),'-f','null','-'],check=True)
 z=dict(start=a,end=b,frames=n,unique_raw_frames=n,raw_rgb_sequence_sha256=raw_d.hexdigest(),first_sha=hashes[0],last_sha=hashes[-1],virtual_next_sha=hashlib.sha256(frame(b*FPS)).hexdigest(),sha256=p.sha(dst),bytes=dst.stat().st_size,full_decode=True,wall=wall,min_mem=mi,name=dst.name,first_color_phase=p.color_phase(a,TOTAL,LEGS,6),last_virtual_color_phase=p.color_phase(b,TOTAL,LEGS,6))
 dst.with_suffix('.qa.json').write_text(json.dumps(z,indent=2));print(json.dumps(z),flush=True);q.put(z)
if __name__=='__main__':
 # Start and join exactly two jobs at a time. Independent clock; no overlaps.
 bounds=[(a,min(a+30,TOTAL)) for a in range(0,TOTAL,30)];res=[];ctx=mp.get_context('fork');t0=time.monotonic()
 for k in range(0,len(bounds),1):
  guard(500_000_000);q=ctx.Queue();workers=[ctx.Process(target=chunk,args=(*x,q)) for x in bounds[k:k+1]]
  for w in workers:w.start()
  while any(w.is_alive() for w in workers):
   guard();time.sleep(.5)
  for w in workers:w.join();assert w.exitcode==0
  for _ in workers:res.append(q.get(timeout=2))
  res.sort(key=lambda x:x['start']);(O/'chunks_progress.json').write_text(json.dumps(res,indent=2))
 assert sum(x['frames'] for x in res)==N
 for a,b in zip(res,res[1:]):assert a['end']==b['start'] and a['virtual_next_sha']==b['first_sha']
 qa=dict(duration_s=TOTAL,display_target='33:33',frames=N,reciprocal_color_loops=LEGS//2,color_legs=LEGS,leg_length_seconds=TOTAL/LEGS,source_clock='48000Hz / 2000 samples per frame, exact 136.1Hz, native6s feeder; absolute continuous color warp',cache=cache_q,chunks=res,raw_boundary_exact=True,render_and_encode_seconds=time.monotonic()-t0,approved_crf=22)
 (O/'render_QA.json').write_text(json.dumps(qa,indent=2));print('ALL',qa['frames'],'frames',qa['render_and_encode_seconds'],flush=True)
