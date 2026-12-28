from pathlib import Path
import hashlib, json, subprocess as sp, math, numpy as np
p=Path('.');N=16080;T=670;FS=48000
def sha(f):return hashlib.file_digest(Path(f).open('rb'),'sha256').hexdigest()
def run(args):return sp.check_output(args)
def ffprobe(f,sel):
 return json.loads(run(['ffprobe','-v','error','-select_streams',sel,'-show_packets','-show_data_hash','sha256','-of','json',str(f)]))['packets']
def probe(f):return json.loads(run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(f)]))
def guard():
 import shutil
 assert shutil.disk_usage('.').free>8.2*2**30
 assert int(next(l.split()[1] for l in open('/proc/meminfo') if l.startswith('MemAvailable:')))*1024>5.5*2**30
guard()
rs=json.loads(Path('stock_receipts.json').read_text());assert len(rs)==56
expected=[];raw_hashes=[];files=[];cursor=0
for r in rs:
 a,b=r['start'],r['end'];assert a==cursor and b-a<=288;cursor=b
 f=Path(f'chunk_{a:05d}_{b:05d}.mp4');q=json.loads(Path(f'qa_{a:05d}_{b:05d}.json').read_text())
 assert sha(f)==q['mp4_sha'] and q['full_decode'] and q['source_sha']=='329229daee432965cc8dda23c96c693a37a226c3ae087c2ce19658b098692dfc'
 assert q['start_frame']==a and q['end_frame']==b and len(q['frame_hashes'])==b-a
 raw_hashes+=q['frame_hashes']; pack=ffprobe(f,'v:0');assert len(pack)==b-a and 'K' in pack[0]['flags']
 expected.extend(x['data_hash'] for x in pack);files.append(f)
assert cursor==N and len(expected)==N and len(set(raw_hashes))==N
Path('concat_010.txt').write_text(''.join("file '"+str(x.resolve())+"'\n" for x in files))
src=Path('relax-432-evening_native_1200s_48k24.flac');assert sha(src)=='329229daee432965cc8dda23c96c693a37a226c3ae087c2ce19658b098692dfc'
final=Path('010_Dense_Cymatics_432Hz_Evening_Unwind_11m11s.mp4')
assert not final.exists()
sp.run(['ffmpeg','-v','error','-nostdin','-f','concat','-safe','0','-auto_convert','0','-i','concat_010.txt','-i',str(src),'-map','0:v:0','-map','1:a:0','-c:v','copy','-af','atrim=end_sample=32160000,afade=t=out:st=655:d=15','-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart','-t','670','-n',str(final)],check=True)
# Packet identity and frame timestamps exact.
v=ffprobe(final,'v:0');assert len(v)==N
assert [x['data_hash'] for x in v]==expected
assert all(int(v[i]['dts'])>int(v[i-1]['dts']) for i in range(1,len(v)))
m=probe(final);vs=next(s for s in m['streams'] if s['codec_type']=='video');au=next(s for s in m['streams'] if s['codec_type']=='audio')
assert (vs['width'],vs['height'],int(vs['nb_frames']),vs['r_frame_rate'])==(1920,1080,N,'24/1')
assert int(au['sample_rate'])==FS and au['channels']==2 and abs(float(vs['duration'])-T)<1e-6 and abs(float(au['duration'])-T)<1/FS
# Fully decode both; count video frames by progress and decoded sample count by reading chunks.
progress=sp.run(['ffmpeg','-hide_banner','-v','error','-nostdin','-xerror','-threads','2','-i',str(final),'-map','0:v:0','-an','-f','null','-','-progress','pipe:1'],capture_output=True,text=True,check=True)
frames=[int(x.split('=')[1]) for x in progress.stdout.splitlines() if x.startswith('frame=')];assert frames[-1]==N
# Compare final AAC against source prefix/taper in bounded float chunks.
p1=sp.Popen(['ffmpeg','-v','error','-i',str(src),'-af','atrim=end_sample=32160000,afade=t=out:st=655:d=15','-f','f32le','-'],stdout=sp.PIPE)
p2=sp.Popen(['ffmpeg','-v','error','-xerror','-i',str(final),'-map','0:a:0','-f','f32le','-'],stdout=sp.PIPE)
count=0;ss=np.zeros(2);yy=np.zeros(2);xy=np.zeros(2);peak=0.;fft_sample=None;leak=0.
while count<FS*T:
 n=min(FS,FS*T-count);a=p1.stdout.read(n*8);b=p2.stdout.read(n*8);assert len(a)==len(b)==n*8
 x=np.frombuffer(a,'<f4').reshape(-1,2).astype('f8');y=np.frombuffer(b,'<f4').reshape(-1,2).astype('f8')
 if count==30*FS:fft_sample=y.copy()
 ss+=(x*x).sum(0);yy+=(y*y).sum(0);xy+=(x*y).sum(0);peak=max(peak,float(np.abs(y).max()));count+=n
assert p1.stdout.read(8)==b'';tail=p2.stdout.read();assert len(tail)<=1023*8 and len(tail)%8==0 # AAC pad: track duration and exact intended sample count certified; report actual extra if any.
assert p1.wait()==0 and p2.wait()==0
corr=xy/np.sqrt(ss*yy);freq=[int(np.argmax(np.abs(np.fft.rfft(fft_sample[:,i])))) for i in range(2)]
assert np.min(corr)>.999 and freq==[432,432]
# actual decoder frame at 2s for source-relevant cover
sp.run(['ffmpeg','-v','error','-ss','2','-i',str(final),'-frames:v','1','-q:v','2','-y','010_actual_t2_final.jpg'],check=True)
qa={'preset':10,'label':'11:11','encoded_seconds':T,'source_sha256':sha(src),'target_frames':N,'raw_unique_frames':len(set(raw_hashes)),'full_video_decoded_frames':frames[-1],'video_packet_identity':True,'monotonic_video_dts':True,'audio_target_pairs':count,'decoder_audio_extra_bytes':len(tail),'audio_source_correlation':corr.tolist(),'source_mode':'equal-channel pure tone','measured_hz':freq,'decoded_peak_dbfs':20*math.log10(peak),'full_decode_passed':True,'master_bytes':final.stat().st_size,'master_sha256':sha(final),'exact_checkpoint_groups':len(rs),'actual_thumbnail_sha':sha('010_actual_t2_final.jpg'),'color_cycles':2,'feeder':'six-second alternating, fine-grain-v2'}
Path('final_qa_010.json').write_text(json.dumps(qa,indent=2));print(json.dumps(qa),flush=True)
