"""Read-only adapter for actual Sacral cutdown receipts. No giant media reads."""
import json, pathlib, argparse
from scheduler import *
def audit(root):
    cases=[]
    for label in ("10:10:10","9:09:09","8:08:08","7:07:07","6:06:06","5:55:55"):
        key=label.replace(":","_")
        h,m,s=map(int,label.split(":"));D=3600*h+60*m+s-1
        def read(prefix):
            f=root/(key+"_"+prefix+"_receipt.json")
            if not f.is_file():return None
            try:
                raw=f.read_bytes(); return json.loads(raw),sha256(raw).hexdigest()
            except (ValueError,OSError):return None
        out={"target":label,"encoded_seconds":D,"expected_frames":24*D,"expected_stereo_pairs":48000*D,"stage":"HOLD_INCOMPLETE_PROOF"}
        stream=read("full_sweep");audio=read("direct_audio");video=read("direct_video")
        try:
            check(stream is not None,"missing actual stream sweep")
            S,Ssha=stream; n=S["full_logical_bytes"];sh=S["full_logical_sha256"]
            check(S["target"]==label and S["duration_s"]==D and S["video_frames"]==24*D and
                S["audio_logical_ticks"]==48000*D and S["total_bytes"]==n and intpos(n) and hexsha(sh) and
                S["status"]=="ACTUAL_TWO_FULL_LOGICAL_STREAM_SHA_SWEEPS_AND_RANDOM_BYTE_REPLAY_PASS_NOT_DIRECT_FULL_DECODE" and
                S["fixed_chunks"]==(n+8*1024**2-1)//(8*1024**2) and S["aligned_random_replay_count"]>0 and
                S["unaligned_replay_count"]>0,"stream proof malformed or duration mismatch")
            out.update(logical_master_sha256=sh,logical_bytes=n,stream_receipt_sha256=Ssha,stage="STREAM_VERIFIED")
            check(audio is not None,"missing actual audio decode")
            A,Asha=audio;ref=A["full_source_packet_ADTS_reference"];act=A["actual_direct_MP4_audio"]
            check(A["status"]=="ACTUAL_FULL_DIRECT_LOGICAL_AUDIO_DECODE_PASS" and A["target"]==label and
                A["pcm_sample_pairs"]==D*48000 and A["independent_PCM_sha_exact"] is True and
                ref["stderr"]==act["stderr"]=="" and act["input_bytes"]==n and act["input_sha256"]==sh and
                hexsha(act["sha256"]) and act["sha256"]==ref["sha256"] and act["bytes"]==ref["bytes"]==D*48000*8,
                "audio proof mismatch")
            out.update(audio_receipt_sha256=Asha,stage="STREAM_AUDIO_VERIFIED")
            check(video is not None,"missing actual full video decode")
            V,Vsha=video
            check(V["status"]=="ACTUAL_FULL_DIRECT_LOGICAL_VIDEO_DECODE_ALL_FRAME_CRC_AND_TIMESTAMPS_MATCH" and
                V["target"]==label and V["decoded_frames"]==24*D and V["full_logical_stream_bytes"]==n and
                V["full_logical_stream_sha256"]==sh and hexsha(V["framecrc_sequence_sha256"]),"video proof mismatch")
            out.update(video_receipt_sha256=Vsha,stage="OFFLINE_AV_CERTIFIED",video_wall_s=V["wall_seconds"],
                       hold="cover and authorized actual transferable route / staging capacity not checked")
        except (ValueError,KeyError,TypeError) as exc:out["hold"]=str(exc)
        cases.append(out)
    return cases
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("receipt_dir",type=pathlib.Path);a=p.parse_args()
    resources=snapshot(a.receipt_dir)
    out={"scope":"offline receipts only; no live transfer read/write; no fresh media decode",
         "resources":resources.__dict__,"resource_policy":Policy().__dict__,"targets":audit(a.receipt_dir)}
    for q in out["targets"]:
        if "logical_bytes" in q:
            n=q["logical_bytes"];floor=Policy().disk_floor
            q.update(minimum_single_staged_free_bytes=n+floor,minimum_double_staged_free_bytes=2*n+floor,
                current_single_stage_disk_fits=resources.disk>=n+floor,current_double_stage_disk_fits=resources.disk>=2*n+floor)
    print(json.dumps(out,indent=2))
