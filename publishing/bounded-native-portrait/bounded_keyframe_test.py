import os,sys,pathlib,json,subprocess,hashlib,selectors,time,shutil,statistics
P=pathlib.Path(__file__).resolve().parent
RAM_FLOOR=5905580032;DISK_FLOOR=15470000000;CHUNK=4;W=720;H=1280;FRAME=W*H*3
spec=json.loads((P/'145_Wavelength_Ascent_Gold_Hollow_Coil_44s.json').read_text())
assert spec['width']==W and spec['height']==H and len(spec['phases'])==173
assert hashlib.file_digest((P/'painter_zoom.mjs').open('rb'),'sha256').hexdigest()=='71fe9a04a8c2a3499a0d9cde5454fe988fdfc006edf9ab46c3af5b6b2521f289'
def mem():return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
def guard():
 m=mem();d=shutil.disk_usage(P).free
 if m<RAM_FLOOR or d<DISK_FLOOR:raise RuntimeError(('RESOURCE_HOLD',m,d))
 return m,d
def rss(pid):
 try:return int(next(x.split()[1] for x in open(f'/proc/{pid}/status') if x.startswith('VmRSS:')))*1024
 except (FileNotFoundError,StopIteration):return 0
ENV=dict(os.environ,UV_THREADPOOL_SIZE='1',VIPS_CONCURRENCY='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
def run(indices,label,sink=None):
 start=guard()[0];sm={**spec,'phases':[spec['phases'][i] for i in indices]};q=P/f'bounded_probe_{label}.json';q.write_text(json.dumps(sm)+'\n')
 proc=subprocess.Popen(['node','--expose-gc',str(P/'render_zoom.mjs'),str(q)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=ENV);sel=selectors.DefaultSelector();sel.register(proc.stdout,selectors.EVENT_READ);os.set_blocking(proc.stdout.fileno(),False)
 n=0;dig=hashlib.sha256();fhash=[];maximum=0;minimum=start;t=time.monotonic();count=0
 try:
  while True:
   minimum=min(minimum,guard()[0]);maximum=max(maximum,rss(proc.pid))
   if time.monotonic()-t>65:raise TimeoutError(label)
   if not sel.select(.2):continue
   b=os.read(proc.stdout.fileno(),min(65536,FRAME-n))
   if not b:break
   if sink is not None:sink(b)
   dig.update(b);n+=len(b)
   if n==FRAME:fhash.append(dig.hexdigest());dig=hashlib.sha256();n=0;count+=1
  assert proc.wait(timeout=10)==0 and count==len(indices) and n==0
 finally:
  sel.close()
  if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 return {'indices':indices,'frame_hashes':fhash,'peak_node_rss_bytes':maximum,'minimum_system_available':minimum,'starting_system_available':start,'elapsed_s':time.monotonic()-t}
if __name__=='__main__':
 assert sys.argv[1:]==['--tiny-equivalence']
 # Eight adjacent source frames including an actual 4-frame restart boundary.
 ids=list(range(44,52));base=run(ids,'baseline');split=[run(ids[:CHUNK],'a'),run(ids[CHUNK:],'b')]
 expected=base['frame_hashes'];actual=sum([x['frame_hashes'] for x in split],[]);assert expected==actual
 second=run([0,86,172],'three_disparate');single=[run([i],f'index_{i}') for i in [0,86,172]];assert second['frame_hashes']==[x['frame_hashes'][0] for x in single]
 result={'raw_pixel_exact':True,'frame_bytes':FRAME,'tested_adjacent':ids,'tested_disparate':[0,86,172],'baseline':base,'chunks':split,'second_baseline':second,'singletons':single,'scope':'11 unique native keyframes, exact RGB24 SHA equality across process restart; no output video and no full render','minimum_system_available':min(x['minimum_system_available'] for x in [base,*split,second,*single]),'max_4frame_node_rss_bytes':max(x['peak_node_rss_bytes'] for x in split),'old_renderer_guard_unchanged':8005580032,'live_floor':RAM_FLOOR}
 (P/'Bounded_Keyframe_Equivalence_Receipt.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
