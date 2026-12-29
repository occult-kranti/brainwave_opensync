"""Additive planner for already-certified no-B-frame stock; no process execution."""
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
@dataclass(frozen=True)
class Stock:
    relative_path:str
    seconds:int
    sha256:str
    cfg_sha256:str
    seam_receipt_sha256:str
    packet_count:int
    no_b_frames:bool
    exact_closed_gop:bool
    def __post_init__(self):
        p=PurePosixPath(self.relative_path)
        if not re.fullmatch(r'[A-Za-z0-9_./-]+',self.relative_path) or p.is_absolute() or '..' in p.parts or any(x.startswith('.') for x in p.parts):
            raise ValueError('safe relative stock path required')
        if type(self.seconds) is not int or self.seconds<1 or self.packet_count!=self.seconds*24:
            raise ValueError('whole-second exact 24fps segment only')
        if self.no_b_frames is not True or self.exact_closed_gop is not True:
            raise ValueError('no unverified GOP or arbitrary cut')
        if not all(re.fullmatch(r'[0-9a-f]{64}',x) for x in (self.sha256,self.cfg_sha256,self.seam_receipt_sha256)):
            raise ValueError('verified receipt bindings required')
def schedule(stock,*,seconds):
    if not stock or sum(x.seconds for x in stock)!=seconds or len({x.cfg_sha256 for x in stock})!=1:
        raise ValueError('nonexact target or incompatible stream configuration')
    # A receipt per occurrence binds actual neighboring geometry/color/source seam.
    # Caller must verify this semantic identity and source audio, not rely on SHA shape.
    return 'ffconcat version 1.0\n'+''.join(f'file {x.relative_path}\nduration {x.seconds}\n' for x in stock)
def command(concat_file,aac_file,temp_output):
    if temp_output in (concat_file,aac_file):raise ValueError('distinct new destination required')
    # Use a brand new destination (-n): old output and originals preserved.
    # Do not use -shortest or -t; require exact audio timeline and post-mux gate.
    return ['ffmpeg','-v','error','-nostdin','-f','concat','-safe','1','-auto_convert','0','-i',concat_file,'-i',aac_file,'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-c','copy','-movflags','+faststart','-n',temp_output]
