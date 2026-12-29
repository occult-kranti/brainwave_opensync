"""Exact-stock capacity projection. No allocation, encode, or upload."""
from dataclasses import dataclass
from math import ceil
@dataclass(frozen=True)
class Segment:
    frames:int
    packet_bytes:int
    repeats:int
    certified:bool
    def __post_init__(self):
        if min(self.frames,self.packet_bytes,self.repeats)<=0 or self.certified is not True:
            raise ValueError("only independently certified complete segments")
def forecast(segments, *,seconds, audio_bytes, retained_new_bytes, scratch_bytes, free_bytes, floor_bytes, other_reserved_bytes=0, faststart_margin=64*1024**2):
    vals=(seconds,audio_bytes,retained_new_bytes,scratch_bytes,free_bytes,floor_bytes,other_reserved_bytes,faststart_margin)
    if any(type(x) is not int or x<0 for x in vals) or seconds==0 or audio_bytes==0:
        raise ValueError("integer seconds and byte counts required")
    if sum(s.frames*s.repeats for s in segments)!=seconds*24:
        raise ValueError("nonexact timeline: require certified terminal segment")
    v=sum(s.packet_bytes*s.repeats for s in segments)
    # Header margin is conservative only after actual MP4 table estimate checked.
    # At 24fps, AAC 48k/1024, 2 streams, reserve 64 bytes per sample packet,
    # with 64MiB minimum for mux metadata and implementation allowance.
    header=max(faststart_margin,64*(seconds*24+ceil(seconds*48000/1024)+1))
    output=v+audio_bytes+header
    direct=retained_new_bytes+scratch_bytes+output
    staged=direct+v+header
    spendable=max(0,free_bytes-floor_bytes-other_reserved_bytes)
    return {"video_payload_bytes":v,"output_upper_estimate_bytes":output,
            "direct_extra_peak_bytes":direct,"staged_extra_peak_bytes":staged,
            "avoided_intermediate_peak_bytes":staged-direct,"spendable_bytes":spendable,
            "direct_admit":direct<=spendable,"staged_admit":staged<=spendable,
            "required_logical_frames":seconds*24,"required_logical_stereo_pairs":seconds*48000}
