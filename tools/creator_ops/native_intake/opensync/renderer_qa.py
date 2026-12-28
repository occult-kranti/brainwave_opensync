"""Local file probe and explicit native renderer receipt contract."""
import json
import os
from fractions import Fraction
from pathlib import Path
import re
import subprocess

from .core import HEX, digest, fingerprint, require


_RELEASE = ("rights_confirmed", "cover_visual_review", "distinct_inventory_verified")
_NATIVE = ("native_audio_verified", "source_window_verified", "visual_phase_verified")


def renderer_receipt(r, job, video, cover, release_evidence=True):
    """Return a copy so a technical check cannot retain any owner clearances."""
    require(type(release_evidence) is bool, "release_evidence must be boolean")
    fields = ("source_sha256", "recipe_sha256", "edition_sha256", "video_sha256", "cover_sha256")
    require(all(isinstance(r.get(x), str) and HEX.fullmatch(r[x]) for x in fields),
            "source/recipe/edition byte identities required")
    require(r["video_sha256"] == video["sha256"] and r["cover_sha256"] == cover["sha256"]
            and r.get("job_key") == job["key"], "renderer receipt binding mismatch")
    meta = job["meta"]
    require(r["edition_sha256"] == digest({
        "source_sha256": r["source_sha256"], "recipe_sha256": r["recipe_sha256"],
        "duration": meta["duration"], "family": meta["family"], "kind": meta["kind"],
    }), "edition recipe mismatch")
    require(all(r.get(k) is True for k in _NATIVE), "renderer native evidence incomplete")
    if release_evidence:
        require(all(r.get(k) is True for k in _RELEASE), "owner release evidence incomplete")
        return dict(r)
    return {**r, **dict.fromkeys(_RELEASE, False),
            "review_required": True, "release_evidence_gate": False}


def _local(path):
    # Queue paths are normally absolute. Do not interpret a relative filename
    # as an FFmpeg option, special stdin name, URI, or network share.
    name = os.fspath(path)
    require(isinstance(name, str) and name and name != "-" and "\x00" not in name
            and not name.startswith(("//", "\\\\"))
            and (Path(name).is_absolute() or not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", name)),
            "local file path required")
    return str(Path(name).absolute())


def _exact(value, field):
    """Parse decimal or rational FFprobe fields without float rounding."""
    text = str(value)
    require(len(text) <= 64 and re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+|/[1-9][0-9]*)?", text),
            "invalid " + field)
    return Fraction(text)


def _timing(track, seconds):
    require(_exact(track.get("start_time"), "start_time") == 0 and
            _exact(track.get("duration"), "duration") == seconds, "native track timing mismatch")
    if "start_pts" in track:
        require(_exact(track["start_pts"], "start_pts") == 0, "native nonzero starting PTS")
    if "duration_ts" in track:
        ticks = _exact(track["duration_ts"], "duration_ts")
        base = _exact(track.get("time_base"), "time_base")
        require(ticks.denominator == 1 and base > 0 and ticks * base == seconds,
                "native duration ticks mismatch")


def _no_rotation(stream):
    tags = stream.get("tags", {})
    require(isinstance(tags, dict), "invalid stream tags")
    for key, angle in tags.items():
        if key.lower() in ("rotate", "rotation"):
            require(_exact(angle, "rotation") == 0, "rotated native stream")
    if "rotation" in stream:
        require(_exact(stream["rotation"], "rotation") == 0, "rotated native stream")
    sides = stream.get("side_data_list", [])
    require(isinstance(sides, list) and all(isinstance(s, dict) for s in sides),
            "invalid stream side data")
    for side in sides:
        if "rotation" in side or side.get("side_data_type") == "Display Matrix":
            require(_exact(side.get("rotation"), "rotation") == 0, "rotated native stream")


def _native_streams(vs, au, fmt, meta):
    duration = meta["duration"]
    expected = {"short": (1080, 1920), "long": (1920, 1080)}
    require((vs["width"], vs["height"]) == expected.get(meta["kind"]), "native geometry mismatch")
    require(not vs.get("disposition", {}).get("attached_pic", 0), "video cannot be cover art")
    require(au.get("channel_layout", "stereo") == "stereo", "native stereo required")
    _no_rotation(vs)
    _no_rotation(fmt)
    for track in (vs, au):
        _timing(track, duration)
    require(_exact(fmt["duration"], "container duration") == duration, "native container duration")
    if "start_time" in fmt:
        require(_exact(fmt["start_time"], "container start") == 0, "native container start")
    require(_exact(vs.get("avg_frame_rate"), "average frame rate") == 24 and
            _exact(vs.get("r_frame_rate", "24/1"), "frame rate") == 24, "native 24 fps required")
    count = duration * 24
    require(str(vs.get("nb_frames")) == str(count), "native frame count mismatch")
    return {"fps": 24, "frames": count, "video_duration": vs["duration"],
            "audio_duration": au["duration"], "video_start": vs["start_time"],
            "audio_start": au["start_time"], "rotation": 0}


def _decoded_frames(output, expected):
    """Require a complete FFmpeg progress record for the last output frame."""
    if isinstance(output, bytes):
        output = output.decode("ascii")
    require(isinstance(output, str), "missing FFmpeg progress")
    last, frame, finished = 0, None, False
    for line in output.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("=")
        require(sep and not finished, "invalid FFmpeg progress")
        value = value.strip()
        if key == "frame":
            require(frame is None and re.fullmatch(r"[0-9]{1,12}", value), "invalid frame counter")
            frame = int(value)
        elif key in ("dup_frames", "drop_frames"):
            require(value == "0", "FFmpeg duplicated or dropped frames")
        elif key == "progress":
            require(value in ("continue", "end") and frame is not None and last <= frame <= expected,
                    "invalid progress counter")
            last, frame, finished = frame, None, value == "end"
    require(finished and last == expected, "incomplete native video decode")
    return last


def probe(job, receipt, run=subprocess.run, timeout=120, decode_timeout=3600,
          release_evidence=True, native=False):
    """Probe both tracks and decode them to a null sink. Native mode is opt-in."""
    require(type(native) is bool and type(release_evidence) is bool, "boolean probe flags required")
    require(type(timeout) in (int, float) and 1 <= timeout <= 120 and
            type(decode_timeout) in (int, float) and 1 <= decode_timeout <= 43200,
            "bounded probe/decode timeout")
    vp, cp = _local(job["vp"]), _local(job["cp"])
    v, c = fingerprint(vp), fingerprint(cp)
    require(v == job["video"] and c == job["cover"], "local media changed")
    checked = renderer_receipt(receipt, job, v, c, release_evidence=release_evidence)
    # Restrict protocol handling on each input, including during autodetection.
    source = ["-protocol_whitelist", "file", "-threads", "1"]
    if native:
        source += ["-f", "mov", "-enable_drefs", "0"]
    p = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
             *source, "-i", vp], capture_output=True, text=True, timeout=timeout, check=True)
    require(getattr(p, "returncode", 0) == 0, "FFprobe failed")
    data = json.loads(p.stdout)
    streams, fmt = data["streams"], data["format"]
    videos = [s for s in streams if s["codec_type"] == "video"]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    require(len(videos) == len(audio) == 1 and len(streams) == 2, "single video + audio stream required")
    vs, au = videos[0], audio[0]
    m, w, h = job["meta"], vs["width"], vs["height"]
    require(vs["codec_name"] == "h264" and au["codec_name"] == "aac" and
            str(au["sample_rate"]) == "48000" and au["channels"] == 2, "expected H264/AAC stereo48k")
    require(abs(float(fmt["duration"]) - m["duration"]) <= .15, "duration mismatch")
    require((m["kind"] == "short" and w >= 1080 and h >= 1920 and abs(w / h - 9 / 16) < .01)
            or (m["kind"] == "long" and w >= 1920 and h >= 1080 and abs(w / h - 16 / 9) < .01),
            "geometry mismatch")
    details = {"width": w, "height": h, "duration": fmt["duration"],
               "audio_channels": 2, "sample_rate": 48000}
    args = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-filter_threads", "1"]
    if native:
        details.update(_native_streams(vs, au, fmt, m))
        args += ["-noautorotate", "-abort_on", "empty_output_stream",
                 "-nostats", "-progress", "pipe:1"]
    args += [*source, "-i", vp, "-map", "0:v:0", "-map", "0:a:0", "-threads", "1"]
    if native:
        # Passthrough avoids frame rate conversion masking a short decode.
        args += ["-fps_mode:v", "passthrough"]
    result = run([*args, "-f", "null", "-"], capture_output=True, timeout=decode_timeout, check=True)
    require(getattr(result, "returncode", 0) == 0, "full decode failed")
    checked.pop("decoded_video_frames", None)
    if native:
        frames = _decoded_frames(result.stdout, details["frames"])
        details["decoded_frames"] = checked["decoded_video_frames"] = frames
    require(fingerprint(vp) == v and fingerprint(cp) == c, "media changed during QA")
    return {**checked, "full_decode_pass": True, "source_verified": True,
            "release_evidence_gate": release_evidence, "native_probe_pass": native,
            "ffprobe_streams": details}
