"""Existing original 136.1Hz native FLAC; contiguous source 0..1760s then
unaltered phase-aligned original40..80s PCM repeat to 2012s, terminal15s taper.
No new tone/music/vocal synthesis. Endpoint native step exact; source rounding 1LSB."""
import subprocess as sp,numpy as np,json,hashlib,time,pathlib,shutil
P=pathlib.Path.cwd();A=P/'meditate-om-cousto_native_1800s_48k24.flac';FS=48000;D=2012;N=D*FS;PREFIX=1760
H=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest();R=json.load(open('136_source_native_QA.json'));assert H(A)==R['source_sha256']=='92454671e4775d7c8041f35b32ffa1434dabe673d49c3f5635e5159c3f6dce63'
assert R['extension_join_native_step_s32']==R['extension_join_repeat_step_s32'] and R['native_boundary_step_s32']==R['repeated_boundary_step_s32'] and R['source_block_repeat_head96_exact']
O=P/'dense_om_2012s';O.mkdir(exist_ok=True);out=O/'om_contiguous_native_2012s.m4a';assert not out.exists() and shutil.disk_usage(P).free>8_150_000_000
def guard():assert shutil.disk_usage(P).free>=8_000_000_000 and int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024>=int(3.5*2**30)
def read(t,d):return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(t),'-i',str(A),'-t',str(d),'-f','s32le','-']),'<i4').reshape(-1,2)
block=read(40,40);assert hashlib.sha256(block.tobytes()).hexdigest()==R['stable_block_40_80_sha256'] and np.array_equal(block[:,0],block[:,1])
tic=time.monotonic();dec=sp.Popen(['ffmpeg','-v','error','-threads','1','-i',str(A),'-t',str(PREFIX),'-f','s32le','-'],stdout=sp.PIPE)
enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-f','s32le','-ar','48000','-ac','2','-i','-','-c:a','aac','-b:a','320k','-threads','1','-movflags','+faststart','-n',str(out)],stdin=sp.PIPE)
src=hashlib.sha256();adapt=hashlib.sha256();peak=0
try:
 for i in range(D):
  if i<PREFIX:
   b=dec.stdout.read(FS*8);assert len(b)==FS*8;x=np.frombuffer(b,'<i4').reshape(-1,2)
  else:
   if i==PREFIX:assert dec.stdout.read(1)==b'' and dec.wait()==0
   j=(i-PREFIX)%40;x=block[j*FS:(j+1)*FS]
  assert np.array_equal(x[:,0],x[:,1]) and x.shape==(FS,2);src.update(x.tobytes())
  if i>=D-15:
   fade=np.clip((N-1-np.arange(i*FS,(i+1)*FS,dtype='f8'))/(15*FS-1),0,1);x=np.rint(x.astype('f8')*fade[:,None]).astype('<i4')
  peak=max(peak,float(abs(x.astype('f8')).max()/2**31));b=x.tobytes();adapt.update(b);enc.stdin.write(b)
  if i%60==0:guard()
 enc.stdin.close();assert enc.wait()==0
except BaseException:
 for proc in [dec,enc]:
  if proc.poll() is None:proc.terminate()
 raise
q=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams'][0];assert q['sample_rate']=='48000' and q['channels']==2 and q['duration_ts']==N
pk=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_packets','-show_data_hash','sha256','-of','json',str(out)]))['packets']
assert pk[0]['pts']==pk[0]['dts']==-1024 and pk[0]['side_data_list'][0]['skip_samples']==1024 and pk[-1]['pts']+pk[-1]['duration']==N and all(a['pts']==a['dts'] and a['pts']+a['duration']==b['pts'] for a,b in zip(pk,pk[1:]))
checks=[]
for t in [20,60,503,1006,1509,1750,1760,1800,1900,1980]:
 b=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(t),'-i',str(out),'-t','10','-f','f32le','-']),'<f4').reshape(-1,2)
 if t<PREFIX:x=read(t,10)
 else:
  j=(t-PREFIX)%40;ids=(np.arange(10*FS)+j*FS)%(40*FS);x=block[ids]
 x=x.astype('f8')/2**31;f=np.fft.rfftfreq(len(b),1/FS);peaks=f[np.argmax(abs(np.fft.rfft(b*np.hanning(len(b))[:,None],axis=0)),axis=0)]
 cor=[float(np.corrcoef(x[:,j],b[:,j])[0,1]) for j in range(2)];assert max(abs(peaks-[136.1,136.1]))<.11 and min(cor)>.995
 checks.append({'t':t,'peaks_hz':peaks.tolist(),'native_pcm_to_AAC_corr':cor,'stereo_max_diff':float(np.max(abs(b[:,0]-b[:,1])))})
sp.run(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(out),'-f','null','-'],check=True)
qa={'artifact':str(out),'bytes':out.stat().st_size,'sha256':H(out),'duration_s':D,'logical_ticks':N,'audio_packets':len(pk),'packet_payload_sequence_sha256':hashlib.sha256(''.join(x['data_hash'] for x in pk).encode()).hexdigest(),'source_pcm_sequence_sha256':src.hexdigest(),'adapted_pcm_sequence_sha256':adapt.hexdigest(),'native_source_sha256':H(A),'source_codec':'FLAC 24bit','source_only_one_continuous_encoder':True,'terminal_fade_s':15,'contiguous_original_prefix_s':PREFIX,'source_repeat_block_s':[40,80],'repeat_extension_s':D-PREFIX,'native_boundary_step_exact':True,'source_repeat_rounding_difference_max_24bit_lsb':1,'peak':peak,'checks':checks,'full_decode':True,'wall_seconds':time.monotonic()-tic}
(O/'om_contiguous_native_2012s_QA.json').write_text(json.dumps(qa,indent=2));print(json.dumps(qa),flush=True)
