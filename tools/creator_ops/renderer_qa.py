"""Local file probe and explicit native renderer receipt contract."""
import json, subprocess,pathlib
from creator_ops import *
def renderer_receipt(r,job,video,cover,release_evidence=True):
    fields=("source_sha256","recipe_sha256","edition_sha256","video_sha256","cover_sha256")
    require(all(HEX.fullmatch(r.get(x,"")) for x in fields),"source/recipe/edition byte identities required")
    require(r["video_sha256"]==video["sha256"] and r["cover_sha256"]==cover["sha256"] and r.get("job_key")==job["key"],"renderer receipt binding mismatch")
    require(r.get("edition_sha256")==digest({"source_sha256":r["source_sha256"],"recipe_sha256":r["recipe_sha256"],"duration":job["meta"]["duration"],"family":job["meta"]["family"],"kind":job["meta"]["kind"]}),"edition recipe mismatch")
    require(all(r.get(k) is True for k in ("native_audio_verified","source_window_verified","visual_phase_verified")),"renderer native evidence incomplete")
    if release_evidence:require(all(r.get(k) is True for k in ("rights_confirmed","cover_visual_review","distinct_inventory_verified")),"owner release evidence incomplete")
    return r
def probe(job,receipt,run=subprocess.run,timeout=120,decode_timeout=3600,release_evidence=True):
    require(1<=timeout<=120 and 1<=decode_timeout<=43200,"bounded probe/decode timeout")
    v=fingerprint(job["vp"]); c=fingerprint(job["cp"])
    require(v==job["video"] and c==job["cover"],"local media changed")
    renderer_receipt(receipt,job,v,c,release_evidence=release_evidence)
    p=run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",job["vp"]],capture_output=True,text=True,timeout=timeout,check=True)
    d=json.loads(p.stdout); streams=d["streams"];videos=[s for s in streams if s["codec_type"]=="video"];audio=[s for s in streams if s["codec_type"]=="audio"]
    require(len(videos)==1 and len(audio)==1 and len(streams)==2,"single video + audio stream required")
    vs,au=videos[0],audio[0];m=job["meta"];w,h=vs["width"],vs["height"]
    require(vs["codec_name"]=="h264" and au["codec_name"]=="aac" and int(au["sample_rate"])==48000 and au["channels"]==2,"expected H264/AAC stereo48k")
    require(abs(float(d["format"]["duration"])-m["duration"])<=.15,"duration mismatch")
    require((m["kind"]=="short" and w>=1080 and h>=1920 and abs(w/h-9/16)<.01) or (m["kind"]=="long" and w>=1920 and h>=1080 and abs(w/h-16/9)<.01),"geometry mismatch")
    # Decoder output discarded; no duplicate media generated.
    run(["ffmpeg","-v","error","-xerror","-nostdin","-threads","2","-i",job["vp"],"-map","0:v:0","-map","0:a:0","-f","null","-"],capture_output=True,timeout=decode_timeout,check=True)
    require(fingerprint(job["vp"])==v and fingerprint(job["cp"])==c,"media changed during QA")
    return {**receipt,"full_decode_pass":True,"source_verified":True,"release_evidence_gate":bool(release_evidence),"ffprobe_streams":{"width":w,"height":h,"duration":d["format"]["duration"],"audio_channels":2,"sample_rate":48000}}
