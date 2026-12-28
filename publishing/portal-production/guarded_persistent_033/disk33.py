"""Disk-only entry point for the unchanged #33 source delta. No implicit render."""
import argparse, contextlib, hashlib, json, os, sys, time, threading
from pathlib import Path
import subprocess as sp, tempfile, shutil, fcntl
if not __debug__: raise SystemExit('HOLD: assertions required')
os.umask(0o077)
sys.dont_write_bytecode=True
P=Path(__file__).resolve().parent
def require(ok,why):
    if not ok: raise RuntimeError('HOLD: '+str(why))
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
require(sha(P/'checksums.json')=='6f78b44fa20257ff37ce86211d97ce0100db5961f79cc72a6c7059e095f61e62','wrong source delta')
for filename,pin in json.loads((P/'checksums.json').read_bytes()).items():
    require(sha(P/filename)==pin,filename)
import guard33 as old
import portal33 as app
import psutil
require(old.P==P and app.P==P and old.D==11600000000 and old.RAM==5905580032 and
        old.HEAP==1073741824 and app.RESERVE==5600000000,'guard constants')
FLOOR=old.RAM+old.HEAP+160000000
BUDGET=old.align(app.RESERVE)
CG=Path('/sys/fs/cgroup')
def optional(path):
    try:return path.read_text().strip()
    except FileNotFoundError:return None
def counters(raw):
    return {} if raw is None else {a[0]:int(a[1]) for a in map(str.split,raw.splitlines()) if len(a)>=2}
def machine():
    # Linux OS view. Do not infer a container cap from visible host RAM.
    info=counters(Path('/proc/meminfo').read_text())
    total=info['MemTotal:']*1024
    avail=info['MemAvailable:']*1024
    vm=psutil.virtual_memory()
    require(0<avail<=total==vm.total and 0<vm.available<=total,'unreliable memory telemetry')
    maxraw=optional(CG/'memory.max')
    cur=optional(CG/'memory.current')
    events=optional(CG/'memory.events')
    limit=None if maxraw in (None,'max') else int(maxraw)
    require(limit is None or (limit>0 and cur is not None),'incomplete memory controller')
    if events is not None:
        e=counters(events)
        oom=('memory.events',e['oom'],e['oom_kill'])
    else:
        raw=optional(Path('/proc/vmstat'))
        e=counters(raw)
        oom=('vmstat',e['oom_kill']) if 'oom_kill' in e else None
    return dict(total=total,available=min(avail,vm.available),limit=limit,
                current=None if cur is None else int(cur),oom=oom)
def headroom(m,allocation):
    # Explicit assignment from workspace control plane, or a verified VM limit.
    # Count ALL system use against that assignment if no controller is exposed.
    lim,cur=m['limit'],m['current']
    avail=m['available'];total=m['total']
    require(0<avail<=total,'invalid memory sample')
    if lim is not None:
        require(cur is not None and 0<=cur<=lim,'missing or invalid memory.current')
        return min(avail,min(lim,allocation or lim)-cur)
    require(allocation is not None and 0<allocation<=total,
            'need trusted workspace RAM limit in bytes. Do not substitute host total, available RAM or a guess')
    return min(avail,allocation-(total-avail))
def bounds(ram,disk,rss,used):
    require(0<rss<old.HEAP,('RSS tree',rss))
    require(ram>=FLOOR,('available RAM',ram,FLOOR))
    require(0<=used<=BUDGET,('disk writes',used,BUDGET))
    require(disk>=old.D+BUDGET-used,('free persistent bytes',disk,old.D+BUDGET-used))
def disk_only(tmp,extra_disk,extra_shm):
    require(tmp is None and extra_shm==0 and extra_disk==app.RESERVE,'only the exact disk-only job is supported')
def idle():
    for p in psutil.process_iter(['pid','name','cmdline']):
        if p.pid==os.getpid():continue
        name=p.info['name'];cmd=p.info['cmdline'] or []
        require(name not in ('ffmpeg','ffprobe','zstd','x264','blender'),('other heavy process',p.pid))
        require(not any(Path(t).name in ('portal33.py','disk33.py','phase_pool.py','supervise151.py',
            'longpack.py','mandel007_job.py','next_139_2x.py','produce.py','finish.py','short.py',
            'continuous143.py','render_visiones_single_outer.mjs') for t in cmd[1:6]),('worker',p.pid))
def cpu_snapshot():
    q=optional(CG/'cpu.max')
    if q is None:return None
    quota,period=q.split()
    require(int(period)>0,'cpu period')
    return (min(len(os.sched_getaffinity(0)),float('inf') if quota=='max' else int(quota)/int(period)),
            counters(optional(CG/'cpu.stat'))['usage_usec'])
def cpu_check(wall,duty,affinity,past,current,quota_wall=None):
    require(len(affinity)>=2 and 2<=wall<=4 and .97<=duty/wall<=1.01,('worker CPU seconds / wall',duty,wall))
    require((past is None)==(current is None),'controller changed')
    if past is None:return None
    require(past[0]==current[0] and current[1]>=past[1],'CPU counter reset')
    # Passive quota observation excludes the timed worker probe.
    interval=wall if quota_wall is None else quota_wall
    require(2<=interval<=4,'quota window')
    spare=past[0]-(current[1]-past[1])/1e6/interval
    require(spare>=.97,('quota spare',spare))
    return spare
def cpu():
    allowed=sorted(os.sched_getaffinity(0));require(len(allowed)>=2,'CPU affinity')
    start=cpu_snapshot();elapsed=None
    if start is not None:
        t=time.monotonic();time.sleep(2.01);end=cpu_snapshot();elapsed=time.monotonic()-t
        require(end and start[0]==end[0] and end[1]>=start[1],'lost quota telemetry')
    else:end=None
    # Actual low-priority single-thread scheduling test. No timing assumptions from cpu count.
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    t=time.monotonic();k=time.thread_time()
    while time.monotonic()-t<2.01:pass
    busy=time.thread_time()-k;wall=time.monotonic()-t
    require(allowed==sorted(os.sched_getaffinity(0)),'affinity changed')
    spare=cpu_check(wall,busy,allowed,start,end,elapsed)
    measured=busy/wall
    return dict(allowed_cpus=allowed,thread_cpu_s=busy,wall_s=wall,worker_cpu=measured,
                quota_spare_cpu=spare,spare_cpu=min(measured,spare) if spare is not None else measured)
def writable():
    kind=sp.check_output(['stat','--file-system','-c','%T',str(P)],text=True).strip()
    require(kind in ('overlayfs','ext2/ext3','ext4','xfs','btrfs','virtiofs','9p','fuseblk','fuse','zfs'),
            ('unverified persistent filesystem',kind))
    require(not (os.statvfs(P).f_flag & os.ST_RDONLY) and P.stat().st_dev!=Path('/dev/shm').stat().st_dev,
            'persistent output path required')
    require(shutil.disk_usage(P).free>=old.D+65536,'insufficient space for file-limit test')
    # Exact same prlimit mechanism as the guarded segment/mux encoders.
    code="import errno,os,resource,signal,sys; signal.signal(signal.SIGXFSZ,signal.SIG_IGN)\n"
    code+="assert resource.getrlimit(resource.RLIMIT_FSIZE)==(4096,4096)\n"
    code+="fd=int(sys.argv[1]);assert os.write(fd,b'x'*4096)==4096\n"
    code+="try: os.write(fd,b'y')\nexcept OSError as e: assert e.errno==errno.EFBIG\nelse: raise RuntimeError('cap failed')"
    with tempfile.TemporaryFile(dir=P) as f:
        fd=f.fileno()
        sp.run(['prlimit','--fsize=4096:4096','--',sys.executable,'-I','-B','-c',code,str(fd)],
               pass_fds=(fd,),check=True)
        require(os.fstat(fd).st_size==4096,'file limit was ineffective')
    return kind
class Live:
    record=old.Guard.record
    def __init__(self,allocation):
        self.lk=threading.RLock();self.me=psutil.Process()
        self.first=machine();self.cap=allocation
        self.start=old.allocations(old.stage);self.last=0;self.used=0
        self.base_time=time.monotonic();self.st=old.P.stat().st_dev
        self.stats=dict(backend='persistent-only',min_ram=2**62,min_disk=2**62,max_rss=0,
                        tmpfs_bound=0,overlay_bound=BUDGET,actual_new_disk=0)
    def __call__(self):
        with self.lk:
            m=machine()
            require(all(m[k]==self.first[k] for k in ('total','limit','oom')),'memory counter changed or OOM observed')
            require(m['oom'] is not None,'no observable OOM counter')
            ram=headroom(m,self.cap)
            rss=self.me.memory_info().rss
            require(rss>0,'RSS unavailable')
            for child in self.me.children(recursive=True):
                try:
                    x=child.memory_info().rss
                    if x==0 and child.status() not in ('dead','zombie'):raise RuntimeError('HOLD: child RSS unavailable')
                    rss+=x
                except psutil.NoSuchProcess:pass
            require(P.stat().st_dev==self.st and (not old.stage.exists() or old.stage.stat().st_dev==self.st),'storage changed')
            disk=shutil.disk_usage(P).free;now=time.monotonic()
            if now-self.last>.5 or disk<old.D+BUDGET-self.used:
                self.used=max(0,old.allocations(old.stage)-self.start);self.last=now
            bounds(ram,disk,rss,self.used)
            s=self.stats
            s.update(min_ram=min(ram,s['min_ram']),min_disk=min(disk,s['min_disk']),
                     max_rss=max(rss,s['max_rss']),actual_new_disk=self.used)
            return dict(ram=ram,disk=disk,rss=rss)

@contextlib.contextmanager
def admitted(tmp,extra_disk,extra_shm,*,allocation=None,probe=False):
    disk_only(tmp,extra_disk,extra_shm)
    require(old.tests()==12 and not (old.stage/'complete.json').exists(),'guards or completed job')
    require((P/'render033.lock').resolve()==P/'render033.lock','invalid lock')
    require(shutil.disk_usage(P).free>=old.D+65536,'no probe headroom')
    require(old.stage.resolve()==old.stage and app.OUT.resolve()==app.OUT,'workdir symlink')
    with (P/'render033.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        idle()
        kind=writable()
        g=Live(allocation)
        print(json.dumps(dict(action='probe' if probe else 'admission',os_memory=g.first,
              workspace_limit=allocation,required_disk=old.D+BUDGET,required_ram=FLOOR,
              disk_free=shutil.disk_usage(P).free,filesystem=kind,prlimit_enforced=True)),flush=True)
        if not probe:g()
        info=cpu()
        print(json.dumps(info),flush=True)
        idle();g()
        if probe:
            print('PROBE PASS. No render or write to the production ledger.',flush=True)
            yield g
            return
        g.record('admission',**info,backend='persistent-only',memory=g.first,workspace_limit=allocation,
                 remaining_disk=extra_disk,remaining_shm=0)
        stop=threading.Event()
        def watch():
            try:
                while not stop.wait(.2):g()
            except BaseException as err:
                print('HELD',repr(err),g.stats,flush=True)
                try:
                    for child in g.me.children(recursive=True):
                        try:child.kill()
                        except psutil.NoSuchProcess:pass
                finally:os._exit(3)
        worker=threading.Thread(target=watch,daemon=True);worker.start()
        try:yield g
        finally:
            stop.set();worker.join();g.last=0;g();print('Accounted',g.stats,flush=True)

def test():
    from unittest.mock import patch
    from types import SimpleNamespace
    require(old.tests()==12,'original guard tests')
    import types
    fake_vm=types.SimpleNamespace(total=12_000_000_000,available=9_730_000_000)
    def files(path):
        if path==Path('/proc/meminfo'):return 'MemTotal: 11718750 kB\nMemAvailable: 9501953 kB'
        if path==Path('/proc/vmstat'):return 'oom_kill 0'
        raise FileNotFoundError(str(path))
    with patch.object(Path,'read_text',files),patch.object(psutil,'virtual_memory',return_value=fake_vm):
        sample=machine()
        require(sample['limit'] is None and sample['current'] is None and sample['oom']==('vmstat',0),'controller absent')
        require(cpu_snapshot() is None and headroom(sample,12_000_000_000)>FLOOR,'disk host fallback')
    good=dict(total=12_000_000_000,available=9_730_000_000,limit=None,current=None,oom=('vmstat',0))
    require(headroom(good,11_000_000_000)==8_730_000_000,'scope')
    require(headroom(dict(good,limit=11_000_000_000,current=3_000_000_000),None)==8_000_000_000,'controller')
    bounds(FLOOR,old.D+BUDGET,old.HEAP-1,0)
    bounds(FLOOR,old.D,old.HEAP-1,BUDGET)
    cpu_check(2,1.95,[0,1],None,None)
    disk_only(None,app.RESERVE,0)
    failures=[]
    def reject(label,f,*args):
        try:f(*args)
        except RuntimeError as e:
            require(str(e).startswith('HOLD:'),e);failures.append(label);return
        raise RuntimeError('accepted: '+label)
    reject('RAM floor',bounds,FLOOR-1,old.D+BUDGET,1,0)
    reject('disk floor',bounds,FLOOR,old.D-1,1,BUDGET)
    reject('staging',bounds,FLOOR,old.D+BUDGET-1,1,0)
    reject('tree cap',bounds,FLOOR,old.D+BUDGET,old.HEAP,0)
    reject('unknown RSS',bounds,FLOOR,old.D+BUDGET,0,0)
    reject('write overrun',bounds,FLOOR,old.D+BUDGET,1,BUDGET+1)
    reject('shared memory path',disk_only,old.SHM,app.RESERVE,0)
    reject('shared memory budget',disk_only,None,app.RESERVE,1)
    reject('changed budget',disk_only,None,0,0)
    reject('unknown assignment',headroom,good,None)
    reject('implausible allocation',headroom,good,good['total']+1)
    reject('missing usage',headroom,dict(good,limit=good['total']),None)
    reject('short CPU sample',cpu_check,1,.99,[0,1],None,None)
    reject('CPU contention',cpu_check,2.,1.93,[0,1],None,None)
    reject('affinity',cpu_check,2.,2.,[0],None,None)
    reject('controller quota',cpu_check,2.,1.99,[0,1],(1,0),(1,70000))
    reject('counter reset',cpu_check,2.,1.99,[0,1],(1,1),(1,0))
    reject('controller lost',cpu_check,2.,1.99,[0,1],(1,0),None)
    with patch.object(psutil,'process_iter',return_value=[SimpleNamespace(pid=-1,info=dict(name='ffmpeg',cmdline=[]))]):
        reject('active worker',idle)
    with patch.dict(globals(),machine=lambda:good),patch.object(shutil,'disk_usage',return_value=SimpleNamespace(free=62_500_000_000)):
        g=Live(12_000_000_000)
        require(g()['ram']==9_730_000_000,'simulated persistent worker')
        with patch.dict(globals(),machine=lambda:dict(good,oom=('vmstat',1))):reject('OOM increment',g)
        with patch.dict(globals(),machine=lambda:dict(good,oom=None)):reject('lost OOM signal',g)
        with patch.dict(globals(),machine=lambda:dict(good,available=FLOOR-1)):reject('live loss of RAM',g)
        with patch.object(g.me,'children',return_value=[SimpleNamespace(memory_info=lambda:SimpleNamespace(rss=old.HEAP))]):
            reject('child exceeds aggregate cap',g)
    with patch.dict(globals(),machine=lambda:dict(good,oom=None)):
        reject('unobservable OOM signal',Live(12_000_000_000))
    print(json.dumps(dict(original_rejections=app.reject_mutations(),persistent_rejections=len(failures),
                          simulated_only=True,checks=failures)),flush=True)

def main():
    import functools
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('test','probe','render'))
    parser.add_argument('--workspace-memory-bytes',type=int,help='Verified assigned RAM ceiling (total), only when scoped')
    opts,rest=parser.parse_known_args()
    if opts.action!='render':require(not rest,'unexpected flags')
    if opts.action=='test':test();return
    reserve=functools.partial(admitted,allocation=opts.workspace_memory_bytes)
    if opts.action=='probe':
        with reserve(None,app.RESERVE,0,probe=True):pass
        return
    require('--confirm-no-other-heavy-worker' in rest,'exclusive worker required')
    # No changes to files in the verified adapter. Replace only its admission context for this process.
    app.exclusive=reserve
    sys.argv=[str(P/'portal33.py'),'render',*rest]
    app.main()
if __name__=='__main__':
    try:main()
    except (OSError,RuntimeError,AssertionError,KeyError,ValueError,sp.CalledProcessError) as e:
        raise SystemExit(f'Admission or execution held ({type(e).__name__}) {e}')
