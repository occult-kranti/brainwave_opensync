"""Manual bounded native canary. Inputs are pre-certified local stock, no encoding."""
import json,hashlib,subprocess,time,pathlib,statistics,os,shutil
def cmd(*args):
 subprocess.run(['ffmpeg','-v','error','-nostdin',*args],check=True,stdout=subprocess.DEVNULL,timeout=90)
def probe(p):
 return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_data_hash','sha256','-show_packets','-show_entries','stream=codec_name,time_base,nb_frames,duration,sample_rate,channels,extradata_hash:packet=stream_index,pts,dts,duration,data_hash,flags','-of','json',str(p)],timeout=30))
def digest_frame(p):
 c=['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(p),'-map','0:v:0','-f','framemd5','-']
 return hashlib.sha256(subprocess.check_output(c,timeout=120)).hexdigest()
def audio_digest(p):
 return hashlib.sha256(subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(p),'-map','0:a:0','-f','s32le','-'],timeout=60)).hexdigest()
def guard():
 m=int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
 if m<5.5*2**30 or shutil.disk_usage('.').free<8*2**30+200_000_000:raise RuntimeError("guard")
def main():
 guard()
 for i in range(4):
  d=probe(f'v{i}.mp4')
  assert len(d['packets'])==144 and d['packets'][0]['flags'].startswith('K')
  assert all(p['pts']==p['dts']==j*1000 and p['duration']==1000 for j,p in enumerate(d['packets']))
  if i==0:cfg=d['streams'][0]['extradata_hash']
  assert d['streams'][0]['extradata_hash']==cfg
 expected_v=[p['data_hash'] for i in range(4) for p in probe(f'v{i}.mp4')['packets']]
 expected_a=[p['data_hash'] for p in probe('native_audio_24.m4a')['packets']]
 timings={'staged':[],'direct':[]}; stock=['-f','concat','-safe','1','-auto_convert','0','-i','list.ffconcat']
 out=['-map_metadata','-1','-c','copy','-movflags','+faststart','-y']
 for j in range(5):
  guard()
  t=time.monotonic();cmd(*stock,'-map','0:v:0',*out,'stage.mp4');cmd('-i','stage.mp4','-i','native_audio_24.m4a','-map','0:v:0','-map','1:a:0',*out,'baseline.mp4')
  timings['staged'].append(time.monotonic()-t)
  guard();t=time.monotonic();cmd(*stock,'-i','native_audio_24.m4a','-map','0:v:0','-map','1:a:0',*out,'direct.mp4');timings['direct'].append(time.monotonic()-t)
 # Container hashes may differ; stream identities must not.
 base,direct=probe('baseline.mp4'),probe('direct.mp4')
 assert base==direct,(base['streams'],direct['streams'])
 assert [p['data_hash'] for p in direct['packets'] if p['stream_index']==0]==expected_v
 assert [p['data_hash'] for p in direct['packets'] if p['stream_index']==1]==expected_a
 assert len(expected_v)==576 and len(expected_a)==1126
 assert all(s['duration']=='24.000000' for s in direct['streams'])
 guard();vd=digest_frame('baseline.mp4');assert vd==digest_frame('direct.mp4')
 ad=audio_digest('direct.mp4');assert ad==audio_digest('baseline.mp4')==audio_digest('native_audio_24.m4a')
 sizes={p:os.path.getsize(p) for p in ['stage.mp4','baseline.mp4','direct.mp4']}
 print(json.dumps({"scope":"24s native prefix, four sequential 6s GOPs; no looping assertion","timings_seconds":timings,"median_seconds":{k:statistics.median(v) for k,v in timings.items()},"sizes":sizes,"packet_hash_and_ticks_match":True,"video_frames":576,"audio_packets":1126,"logical_pairs":1152000,"decoded_video_frame_digest":vd,"decoded_audio_digest":ad},indent=2))
if __name__=='__main__':main()
