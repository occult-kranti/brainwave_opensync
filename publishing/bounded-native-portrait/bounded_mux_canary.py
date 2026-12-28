"""Tiny exact end-to-end packet equivalence; no 43s render."""
import bounded_keyframe_test as k
import os,sys,threading,time,subprocess as sp,json,select,hashlib,pathlib
P=k.P;assert sys.argv[1:]==['--tiny-canary'];src=P.parent/'sand33/levitation-wavelength-ascent_native_360s_48k24.flac';assert k.hashlib.file_digest(src.open('rb'),'sha256').hexdigest()=='3fe034cde033d90d2efd4182806f8329915b67860d0afd6b8db1311dbb8fdabf'
F='[0:v]framerate=fps=24:interp_start=0:interp_end=255:scene=100,format=rgba[b];[2:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(24*TB),fade=t=out:st=2:d=4:alpha=1[o];[b][o]overlay=0:0:format=auto,format=yuv420p[v]'
def bounded_mux(label,parts):
 start=k.guard()[0];out=P/f'bounded_canary_v2_{label}.mp4'
 args=['ffmpeg','-v','error','-nostdin','-filter_complex_threads','1','-filter_threads','1','-threads','1','-thread_queue_size','2','-f','rawvideo','-pix_fmt','rgb24','-s','720x1280','-r','4','-i','pipe:0','-ss','24','-i',str(src),'-threads','1','-framerate','24','-i',str(P/'opening_combined.png'),'-filter_complex',F,'-map','[v]','-map','1:a','-frames:v','48','-t','2','-c:v','libx264','-threads','1','-preset','veryfast','-crf','19','-maxrate','8M','-bufsize','16M','-c:a','aac','-aac_pns','0','-b:a','320k','-movflags','+faststart','-n',str(out)]
 ff=sp.Popen(args,stdin=sp.PIPE,stderr=sp.PIPE,env=k.ENV);fd=ff.stdin.fileno();os.set_blocking(fd,False);peak=0;minimum=start;last=time.monotonic();receipts=[]
 def sink(b):
  nonlocal peak,minimum,last
  buf=memoryview(b)
  while buf:
   m,d=k.guard();minimum=min(minimum,m);peak=max(peak,k.rss(ff.pid));assert ff.poll() is None,'ffmpeg exited early'
   if time.monotonic()-last>15:raise TimeoutError('ffmpeg pipe stalled')
   if select.select([],[fd],[],.2)[1]:
    n=os.write(fd,buf);buf=buf[n:];last=time.monotonic()
 try:
  for j,idx in enumerate(parts):receipts.append(k.run(idx,f'mux_{label}_{j}',sink))
  ff.stdin.close();assert ff.wait(timeout=20)==0,ff.stderr.read()
 finally:
  if ff.poll() is None:ff.kill();ff.wait(timeout=5)
 probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(out)]));assert probe['streams'][0]['nb_frames']=='48' and int(probe['streams'][1]['duration_ts'])==96000
 decoded=sp.check_output(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(out),'-map','0:v','-f','framemd5','-']);assert len([l for l in decoded.splitlines() if l and not l.startswith(b'#')])==48
 pcm=sp.check_output(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(out),'-map','0:a','-t','2','-f','s32le','-']);assert len(pcm)==96000*8
 return {'label':label,'video_bytes':out.stat().st_size,'video_sha256':hashlib.file_digest(out.open('rb'),'sha256').hexdigest(),'decoded_video_framemd5_sha':hashlib.sha256(decoded).hexdigest(),'decoded_audio_pcm_sha':hashlib.sha256(pcm).hexdigest(),'source_raw_frames':sum([r['frame_hashes'] for r in receipts],[]),'peak_ffmpeg_rss_bytes':peak,'max_node_rss_bytes':max(r['peak_node_rss_bytes'] for r in receipts),'minimum_system_available_bytes':min(minimum,*[r['minimum_system_available'] for r in receipts]),'elapsed_s':time.monotonic()-last}
a=bounded_mux('single',[list(range(9))]);b=bounded_mux('chunked',[list(range(4)),list(range(4,8)),[8]])
for field in ('source_raw_frames','decoded_video_framemd5_sha','decoded_audio_pcm_sha','video_sha256'):assert a[field]==b[field],field
r={'stage':'TINY_2S_EQUIVALENCE_PASS','identical_mp4_bytes':True,'identical_decoded_video_and_audio':True,'baseline':a,'chunked':b,'scope':'2s canary, 9 source keyframes, independent process chunks passed through one uninterrupted interpolation/overlay/AAC encoder, no full render; conservative admission for production derived separately','old_guard_unchanged':8005580032,'live_floor':k.RAM_FLOOR}
(P/'Bounded_Mux_Equivalence_Receipt.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True)
