"""Bounded source-video loop + native AAC mux, dry-run by default.
No external network or publication. Requires explicit local --execute and resource guard.
"""
from pathlib import Path
from fractions import Fraction
import argparse, hashlib, json, math, os, shutil, subprocess, sys, time
FPS=24; SECONDS=1800; LOOP_SECONDS=25; LOOP_FRAMES=600
RAM_FLOOR=5_905_580_000; RAM_RESERVE=256*1024**2; DISK_FLOOR=15_472_890_000
def guard(directory, growth=0):
    with open('/proc/meminfo') as f: mem=int(next(l.split()[1] for l in f if l.startswith('MemAvailable:')))*1024
    disk=shutil.disk_usage(directory).free
    if mem<RAM_FLOOR+RAM_RESERVE or disk<DISK_FLOOR+growth+16*1024**2: raise RuntimeError(f'RESOURCE HOLD: MemAvailable={mem}, disk={disk}, growth={growth}')
    return mem,disk
def sha(path,guard_dir=None):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        while b:=f.read(1024*1024):
            h.update(b)
            if guard_dir is not None and f.tell()%(32*1024**2)==0:
                guard(guard_dir)
                if hasattr(os,'posix_fadvise'): os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
        if hasattr(os,'posix_fadvise'): os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
    return h.hexdigest()
def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-show_data_hash','sha256','-of','json',str(path)]))
def stream_packets(path,sel):
    # JSON lines not used here: compact stream has constant memory; side_data such as skip_samples preserved verbatim.
    p=subprocess.Popen(['ffprobe','-v','error','-select_streams',sel,'-show_packets','-show_data_hash','sha256','-show_entries',
      'packet=pts,dts,duration,size,flags,data_hash:packet_side_data=side_data_type,skip_samples,discard_padding,skip_reason,discard_reason','-of','compact=p=0:nk=0',str(path)],stdout=subprocess.PIPE,text=True)
    rec=None
    try:
        for line in p.stdout:
            line=line.strip()
            if not line: continue
            d=dict(item.split('=',1) for item in line.split('|') if '=' in item)
            if 'pts' in d:
                if rec is not None: yield rec
                rec=d
            elif rec is not None: 
                if any(k in rec for k in d): raise ValueError('unexpected duplicate packet field')
                rec.update(d)
        if rec is not None: yield rec
        if p.wait()!=0: raise RuntimeError('ffprobe packet scan failed')
    finally:
        if p.poll() is None: p.kill();p.wait()
def audio_receipt(path,guard_dir=None):
    p=probe(path);a=[x for x in p['streams'] if x['codec_type']=='audio']
    if len(a)!=1: raise ValueError('expected one audio stream')
    a=a[0]
    if a['codec_name']!='aac' or int(a['channels'])!=2 or int(a['sample_rate'])!=48000 or Fraction(a['time_base'])!=Fraction(1,48000) or Fraction(a['duration'])!=1800: raise ValueError('unexpected native audio stream')
    h=hashlib.sha256();n=0;first=last=None
    for row in stream_packets(path,'a:0'):
        if 'data_hash' not in row: raise ValueError('missing AAC payload digest')
        if first is None:first=row
        last=row
        h.update((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode());n+=1
        if guard_dir is not None and n%10000==0:guard(guard_dir)
    if n!=84376:raise ValueError(f'unexpected packet count {n}')
    return {'sha256':sha(path,guard_dir),'bytes':Path(path).stat().st_size,'packets':n,'packet_and_timing_sha256':h.hexdigest(),'first':first,'last':last,'logical_s':1800,'audio_extradata_hash':a.get('extradata_hash'),'audio_extradata_size':a.get('extradata_size')}
def choose_loop(frames,prior_lag,first_count=96):
    """Low-res actual decoded RGB recurrence, local velocity comparison and bounded adjacent gate."""
    import numpy as np
    f=np.asarray(frames,dtype=np.uint8)
    delta_frame=lambda x,y: x.astype(np.int16)-y.astype(np.int16)
    if len(f)<prior_lag+first_count+5: raise ValueError('insufficient actual visual frames')
    adj=[float(np.abs(delta_frame(f[i],f[i-1])).mean()) for i in range(1,len(f))]; baseline=float(np.quantile(adj,.95))
    out=[]
    for k in range(prior_lag-3,prior_lag+4):
        for i in range(2,first_count):
            a,b=f[i-2:i+3],f[i+k-2:i+k+3]
            rec=float(np.abs(delta_frame(a,b)).mean())
            seam=float(np.abs(delta_frame(f[i+k-1],f[i])).mean())
            delta=float(np.abs(delta_frame(f[i],f[i-1])-delta_frame(f[i+k],f[i+k-1])).mean())
            if rec<=max(.4,baseline*1.25) and seam<=max(.4,baseline*1.5) and delta<=max(.5,baseline*1.75):
                out.append((rec+seam+delta,i,k,rec,seam,delta))
    if not out:raise RuntimeError('NO CERTIFIED RECURRENCE; hold, no blind repeat')
    _,i,k,rec,seam,delta=min(out)
    return {'start_frame':i,'source_frames':k,'recurrence_mean_rgb':rec,'seam_mean_rgb':seam,'velocity_error_rgb':delta,'adjacent_p95':baseline}
def lowres_window(path,origin,lag,d):
    import numpy as np
    guard(d)
    raw=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-ss',str(origin),'-i',str(path),'-an','-frames:v',str(lag+103),'-vf','scale=160:90:flags=area','-pix_fmt','rgb24','-f','rawvideo','-'])
    guard(d)
    return np.frombuffer(raw,np.uint8).reshape(-1,90,160,3)
def run(args,d,growth=0):
    guard(d,growth);p=subprocess.Popen(args)
    try:
        while p.poll() is None:
            guard(d,growth);time.sleep(.5)
        if p.returncode:raise subprocess.CalledProcessError(p.returncode,args)
    finally:
        if p.poll() is None:p.terminate();p.wait()
    guard(d,growth)
def encode_kernel(src,origin,candidate,d):
    out=d/'kernel25s.mp4';assert not out.exists()
    start=candidate['start_frame'];count=candidate['source_frames'];end=start+count
    vf=f'trim=start_frame={start}:end_frame={end},setpts=(PTS-STARTPTS)*{LOOP_FRAMES}/{count},fps={FPS},trim=end_frame={LOOP_FRAMES},setpts=N/{FPS}/TB'
    run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-ss',str(origin),'-i',str(src),'-an','-vf',vf,'-frames:v',str(LOOP_FRAMES),'-c:v','libx264','-threads','2','-preset','fast','-crf','18','-pix_fmt','yuv420p','-g','120','-keyint_min','120','-sc_threshold','0','-bf','0','-x264-params','open-gop=0:nal-hrd=none','-video_track_timescale','24000','-movflags','+faststart','-n',str(out)],d,100*1024**2)
    return out
def vframes(path,indices,w=1920,h=1080):
    import numpy as np
    filt='select='+ '+'.join(f'eq(n\\,{i})' for i in indices)
    raw=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-i',str(path),'-an','-vf',filt,'-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','-'])
    arr=np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)
    if len(arr)!=len(indices):raise RuntimeError('frame extraction mismatch')
    return arr

def motion_receipt(frames, expected_frames=LOOP_FRAMES, fps=FPS):
    """Inspect one decoded encoded period. Heuristic QC, not flash-safety certification.
    Only the previous small RGB frame and O(period_frames) scalar metrics are retained.
    Holds for static, long interior freeze or conspicuous adjacent transitions.
    """
    import numpy as np
    if expected_frames<3 or fps<1:raise ValueError('invalid motion gate settings')
    prev=None;adj=[];luma=[];fraction=[];n=0
    for f in frames:
        f=np.asarray(f)
        if f.dtype!=np.uint8 or f.ndim!=3 or f.shape[-1]!=3 or not all(f.shape):
            raise ValueError('invalid decoded RGB frame')
        if prev is not None:
            if f.shape!=prev.shape:raise ValueError('decoded frame dimensions changed')
            d=f.astype(np.int16)-prev.astype(np.int16)
            mag=np.abs(d)
            adj.append(float(mag.mean()))
            # Signed whole-frame luma delta, not averaged pixel magnitudes.
            luma.append(abs(float(np.dot(d.mean(axis=(0,1)),[.2126,.7152,.0722]))))
            fraction.append(float((mag.max(axis=2)>30).mean()))
        n+=1
        if n>expected_frames:raise ValueError('extra encoded-period decoded frame')
        prev=f.copy()
    if n!=expected_frames:raise ValueError('encoded-period decoded frame count mismatch')
    a=np.asarray(adj);l=np.asarray(luma);p=np.asarray(fraction)
    med=float(np.median(a));mad=float(np.median(np.abs(a-med)))
    lm=float(np.median(l));ld=float(np.median(np.abs(l-lm)))
    # Absolute floor prevents normal slow near-black fluctuations from
    # being flagged solely because relative background differences are tiny.
    change_limit=max(12.,med+8*max(.25,1.4826*mad))
    luma_limit=max(12.,lm+8*max(.25,1.4826*ld))
    abrupt=np.flatnonzero(((a>change_limit)&(p>.20))|(l>luma_limit))
    moving=a>.08
    active=float(moving.mean())
    longest=cur=0
    for x in moving:
        cur=0 if x else cur+1
        longest=max(longest,cur)
    flags=[]
    if active<.05:flags.append('STATIC_PERIOD')
    elif longest>=fps:flags.append('INTERIOR_FREEZE')
    if len(abrupt):flags.append('ABRUPT_INTERIOR_CHANGE')
    candidates=[{'from_frame':int(i),'to_frame':int(i+1),'mean_abs_rgb':float(a[i]),
                 'absolute_mean_luma_delta':float(l[i]),'fraction_pixels_channel_delta_gt30':float(p[i])}
                for i in abrupt[:32]]
    return {'status':'VISUAL_INTERIOR_REVIEW_REQUIRED' if flags else 'INTERIOR_MOTION_QA_PASS',
            'decoded_frames':n,'fps':fps,'active_adjacent_fraction':active,
            'longest_near_identical_adjacent_run':longest,
            'adjacent_median_rgb':med,'adjacent_p95_rgb':float(np.quantile(a,.95)),
            'adjacent_max_rgb':float(a.max()),'whole_frame_luma_max_delta':float(l.max()),
            'cut_mean_rgb_threshold':change_limit,'cut_luma_threshold':luma_limit,
            'flagged_transition_count':int(len(abrupt)),'candidate_transitions':candidates,
            'flags':flags,'method':'one encoded period, low-resolution RGB motion/cut heuristic; not photosensitivity certification'}
def encoded_period_motion(kernel,d):
    """Read only one encoded period, one 160x90 RGB frame at a time."""
    import numpy as np
    guard(d);w,h=160,90;size=w*h*3
    p=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-i',str(kernel),
       '-an','-frames:v',str(LOOP_FRAMES+1),'-vf','scale=160:90:flags=area',
       '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
    def frames():
        count=0
        while True:
            b=p.stdout.read(size)
            if not b:break
            if len(b)!=size:raise RuntimeError('truncated encoded-period RGB frame')
            count+=1
            if count%FPS==0:guard(d)
            yield np.frombuffer(b,np.uint8).reshape(h,w,3)
    try:
        result=motion_receipt(frames())
        if p.wait()!=0:raise RuntimeError('encoded-period interior decode failed')
        guard(d)
        return result
    finally:
        p.stdout.close()
        if p.poll() is None:p.kill();p.wait()

def seam_receipt(kernel,d):
    import numpy as np
    guard(d)
    p=probe(kernel);v=[s for s in p['streams'] if s['codec_type']=='video'][0]
    if (v['width'],v['height'],int(v['nb_frames']),Fraction(v['duration']),Fraction(v['r_frame_rate']))!=(1920,1080,600,25,24):raise RuntimeError('wrong kernel geometry/timing')
    f=vframes(kernel,[0,1,598,599])
    def met(x,y):
        a=np.abs(x.astype(np.int16)-y.astype(np.int16));return float(a.mean()),float((a>30).mean())
    seam=met(f[3],f[0]);adj=[met(f[0],f[1]),met(f[2],f[3])]
    if seam[0]>max(.5,2*max(x[0] for x in adj)) or seam[1]>.005:raise RuntimeError(f'FULL RES SEAM HOLD: {seam} vs {adj}')
    interior=encoded_period_motion(kernel,d)
    if interior['flags']:raise RuntimeError('ENCODED INTERIOR REVIEW HOLD: '+json.dumps(interior,sort_keys=True))
    rows=list(stream_packets(kernel,'v:0'))
    if len(rows)!=600 or 'K' not in rows[0]['flags'] or any(int(x['pts'])!=i*1000 or int(x['dts'])!=i*1000 or int(x['duration'])!=1000 for i,x in enumerate(rows)):raise RuntimeError('kernel packet timing/closed GOP gate')
    return {'seam':seam,'adjacent':adj,'video_packets':rows,'kernel_sha256':sha(kernel),'geometry':[1920,1080,24],'period_frames':600,'encoded_period_motion':interior}
def verify_video_rows(rows,template,count):
    n=0
    for row in rows:
        if n>=len(template)*count:raise RuntimeError('extra video packet')
        base=template[n%len(template)];expected=int(base['pts'])+600000*(n//len(template))
        if int(row['pts'])!=expected or int(row['dts'])!=expected or row['duration']!=base['duration'] or row['data_hash']!=base['data_hash'] or row['size']!=base['size'] or row['flags']!=base['flags']:raise RuntimeError(f'video packet mismatch {n}')
        n+=1
    if n!=len(template)*count:raise RuntimeError(f'video packet total {n}')
    return n
def boundary_decode(out,kernel,d):
    import numpy as np
    guard(d)
    raw=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-ss','24','-i',str(out),'-an','-vf','select=eq(n\\,23)+eq(n\\,24)','-frames:v','2','-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','-'])
    f=np.frombuffer(raw,np.uint8).reshape(-1,1080,1920,3);assert len(f)==2
    expected=vframes(kernel,[0,599]);assert np.array_equal(f[0],expected[1]) and np.array_equal(f[1],expected[0]),'decoded concat boundary mismatch'
    return {'before':hashlib.sha256(f[0].tobytes()).hexdigest(),'after':hashlib.sha256(f[1].tobytes()).hexdigest(),'actual_repeated_boundary_equal_to_kernel':True}
def mux_exact(kernel,audio,out,d,kr,ar):
    count=SECONDS//LOOP_SECONDS
    if count*LOOP_SECONDS!=SECONDS:raise ValueError('not an integral period')
    growth=kernel.stat().st_size*count+Path(audio).stat().st_size+64*1024**2
    guard(d,2*growth)
    lst=d/'repeat.ffconcat';lst.write_text('ffconcat version 1.0\n'+''.join("file 'kernel25s.mp4'\nduration 25.000000\n" for _ in range(count)))
    run(['ffmpeg','-hide_banner','-loglevel','error','-f','concat','-safe','1','-auto_convert','0','-i',str(lst),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c','copy','-video_track_timescale','24000','-movflags','+faststart','-n',str(out)],d,growth)
    actual=audio_receipt(out,d)
    if actual['packet_and_timing_sha256']!=ar['packet_and_timing_sha256'] or actual['audio_extradata_hash']!=ar['audio_extradata_hash']:raise RuntimeError('AAC bitstream/PTS/DTS/sample trim mismatch')
    n=verify_video_rows(stream_packets(out,'v:0'),kr['video_packets'],count)
    if n!=SECONDS*FPS:raise RuntimeError('wrong video frame count')
    boundary=boundary_decode(out,kernel,d)
    p=probe(out);assert Fraction(p['format']['duration'])==SECONDS
    return {'output_sha256':sha(out,d),'bytes':out.stat().st_size,'video_packets':n,'audio_packet_and_timing_sha256':actual['packet_and_timing_sha256'],'duration_s':1800,'exact_kernel_repeats':count,'decoded_boundary':boundary,'seam_qa':{k:v for k,v in kr.items() if k!='video_packets'}}
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--source-sha',required=True);p.add_argument('--audio',required=True,type=Path);p.add_argument('--audio-sha',required=True);p.add_argument('--origin',type=int,default=30);p.add_argument('--lag',type=int,required=True);p.add_argument('--outdir',type=Path,required=True);p.add_argument('--execute',action='store_true');a=p.parse_args()
    if not a.execute:
        print(json.dumps({'status':'DRY_RUN_ONLY','source':str(a.source),'audio':str(a.audio),'loop_seconds':25,'repeat_count':72,'mode':'existing clean landscape source interval, actual recurrence and native AAC gates, no publish'}));return
    guard(a.outdir.parent);assert sha(a.source)==a.source_sha and sha(a.audio)==a.audio_sha
    pv=[v for v in probe(a.source)['streams'] if v['codec_type']=='video'];assert len(pv)==1 and (pv[0]['width'],pv[0]['height'],Fraction(pv[0]['r_frame_rate']))==(1920,1080,24)
    assert a.origin>=15 and a.lag>=450
    a.outdir.mkdir(mode=0o700,exist_ok=False);d=a.outdir.resolve();ar=audio_receipt(a.audio)
    cand=choose_loop(lowres_window(a.source,a.origin,a.lag,d),a.lag)
    k=encode_kernel(a.source,a.origin,cand,d);kr=seam_receipt(k,d)
    # Cover is genuine decoded opening-phase artwork, not source-preset text.
    run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-ss','12','-i',str(k),'-frames:v','1','-n',str(d/'actual_cover_frame.png')],d)
    out=d/'exact_preview_1800s.partial.mp4'
    r=mux_exact(k,a.audio,out,d,kr,ar)
    out.rename(d/'exact_preview_1800s.mp4')
    manifest={'status':'LOCAL_PACKET_QA_PASS_NOT_UPLOADED','origin_s':a.origin,'source_sha256':a.source_sha,'audio_source':ar,'source_frame_selection':cand,'cover_sha256':sha(d/'actual_cover_frame.png'),**r}
    (d/'receipt.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest))
if __name__=='__main__':main()
