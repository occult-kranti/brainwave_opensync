"""Local-only handoff from original OpenSync QA to a new Creator Ops queue."""
import json
import re

from . import renderer_qa
from .core import canonical, digest, require
from .evidence import inspect_bound
from .local_media import read_small

OWNER_FLAGS = ("rights_confirmed", "cover_visual_review", "distinct_inventory_verified")
NATIVE_FLAGS = ("native_audio_verified", "source_window_verified", "visual_phase_verified")
TARGETS = {
    70: "1:11", 141: "2:22", 4270: "1:11:11", 8541: "2:22:22",
    12812: "3:33:33", 17083: "4:44:44", 21354: "5:55:55",
}


def read_json(path):
    """Fail closed for duplicate JSON keys, non-finite numeric values and large files."""
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "JSON contains duplicate keys")
            result[key] = value
        return result
    value = json.loads(read_small(path), object_pairs_hook=unique)
    require(isinstance(value, dict), "expected JSON object")
    canonical(value)
    return value


def editions(proof):
    """Include legacy family spelling in both directions for remote reconciliation."""
    fields = {k: proof[k] for k in ("source_sha256", "recipe_sha256", "duration", "family", "kind")}
    require(digest(fields) == proof["edition_sha256"], "inconsistent edition")
    result = {proof["edition_sha256"]}
    if fields["family"] == "Ascend":
        result.add(digest(dict(fields, family="Ascend Portal")))
    require(set(proof["aliases"]) <= result, "unexpected legacy edition")
    return result


def _opening_tone(raw, stages, meta, tones):
    """Check the extra labeling and timing obligations for a two-tone Short."""
    require(len(stages) == 2 and raw["source_mode"] == "equal-channel pure tone",
            "only two equal-channel stages support an opening tone")
    # inspect_bound already verifies each window against its containing stage.
    # For a change, require explicit endpoints and complete decoded coverage.
    end = 0
    for window in raw["frequency_windows"]:
        left, right = window["peaks_hz"]
        require(left == right and window["start_s"] == end and
                type(window.get("end_s")) in (float, int) and window["end_s"] > end,
                "expected contiguous equal-channel decoded windows")
        end = window["end_s"]
    require(end == meta["duration"], "decoded windows do not cover the entire Short")

    opening, closing = (f"{tone:g} Hz" for tone in tones)
    require(opening != closing and meta["frequency"] == opening,
            "metadata must identify the distinct opening frequency")
    caption = raw.get("caption")
    require(isinstance(caption, list) and len(caption) == 3 and
            caption[:2] == [opening, "EQUAL-CHANNEL PURE TONE"] and
            isinstance(caption[2], str) and re.search(r"\bOPENING TONE$", caption[2]),
            "receipt must label the opening tone")
    prefix = opening + " Opening Tone"
    title = meta["title"]
    require(title.startswith(prefix) and title[len(prefix):].startswith(" ") and
            not re.search(r"\d\s*Hz\b|\b(?:constant|static|continuous|pure tone)\b",
                          title[len(prefix):], re.I), "title must identify the opening tone")
    lines = meta["description"].splitlines()
    require(lines and lines[0] == f"{opening} → {closing} · equal channels",
            "description must start with both measured tones in order")


def prepare(receipt, video, cover, meta):
    """Read each master once when staging. Reverification happens at separate gates."""
    proof, raw, (v, c) = inspect_bound(receipt, video, cover)
    editions(proof)
    require(all(proof[k] == meta[k] for k in ("duration", "kind", "family")),
            "metadata and edition disagree")
    require(re.fullmatch(r"UC[A-Za-z0-9_-]{22}", meta["channel"]), "exact channel ID required")
    require(c["bytes"] <= 2 * 1024**2, "cover exceeds 2 MiB")
    target = TARGETS.get(meta["duration"])
    require(target and raw.get("display_target") == target and
            re.search(r"(?<![\d:])" + re.escape(target) + r"(?![\d:])", meta["title"]),
            "encoded duration, display label and title must agree")
    if proof["kind"] == "short":
        stages = raw["source_signals"]
        stages = [stages] if isinstance(stages, dict) else stages
        pairs = [s["measured_peaks_hz"] for s in stages]
    else:
        pairs = [w["peaks_hz"] for w in raw["audio"]["measured_frequency_windows"]]
    mode = "equal-channel" if pairs[0][0] == pairs[0][1] else "binaural"
    require(mode == meta["mode"], "metadata channel mode disagrees with source")
    frequency = re.fullmatch(r"(\d+(?:\.\d+)?)\s*Hz", meta["frequency"], re.I)
    require(frequency and float(frequency[1]) > 0, "frequency must be in Hz")
    # Match the renderer's four-decimal precision for measured stage peaks.
    # Equal tones may differ by floating-point noise between source windows.
    tones = [round(left, 4) for left, _ in pairs]
    if proof["kind"] == "short" and mode == "equal-channel" and len(set(tones)) > 1:
        _opening_tone(raw, stages, meta, tones)
    else:
        for left, right in pairs:
            actual = left if mode == "equal-channel" else abs(left - right)
            require(abs(actual - float(frequency[1])) < .01, "frequency differs from measured source")
    require(re.search(r"(?<![\d.])" + re.escape(frequency[1]) + r"\s*Hz\b", meta["title"], re.I),
            "frequency missing from title")
    require(mode != "equal-channel" or not re.search(r"\bbinaural\b", meta["title"], re.I),
            "equal-channel source labelled binaural")
    return proof, v, c


def _release(proof, technical):
    return {**technical, **dict.fromkeys(OWNER_FLAGS, True), "release_evidence_gate": True,
            "review_required": False, "technical_sha256": digest(technical),
            "receipt_sha256": proof["receipt_sha256"]}


def validate_release(job, binding, review):
    """Require exactly the saved strict decode, with just the explicit reviews added."""
    tech, proof = binding["technical"], binding["proof"]
    require(tech and tech.get("native_probe_pass") is True and tech.get("full_decode_pass") is True,
            "native full decode required")
    require(tech["job_key"] == job["key"] and
            all(tech[k] == v for k, v in proof.items()) and
            all(proof[k] == job["meta"][k] for k in ("duration", "family", "kind")),
            "technical proof changed")
    editions(proof)
    require(canonical(review) == canonical(_release(proof, tech)), "exact native review required")


def verify(q, key, decode_timeout=3600):
    """Real local decode outside the transaction. A successful decode leaves a DRAFT."""
    job, binding = q.row(key), q.binding(key)
    q.check_identity(job)
    require(binding and job["state"] == "DRAFT" and not job["token"], "expected native draft")
    proof = binding["proof"]
    require(not binding["technical"], "already verified; inspect the saved result")
    receipt = {**proof, "job_key": key, **dict.fromkeys(NATIVE_FLAGS, True),
               **dict.fromkeys(OWNER_FLAGS, False)}
    tech = renderer_qa.probe(job, receipt, native=True, release_evidence=False,
                             decode_timeout=decode_timeout)
    require(tech.get("native_probe_pass") is True and tech["release_evidence_gate"] is False and
            all(tech[k] is False for k in OWNER_FLAGS) and tech["review_required"] is True,
            "expected technical-only proof")
    with q.atomic():
        require(q.row(key) == job and q.binding(key) == binding, "draft changed during verification")
        q.c.execute("UPDATE native_bindings SET technical=? WHERE job_key=?",
                    (canonical(tech), key))
    return tech


def review_fields(q, key):
    job, binding = q.row(key), q.binding(key)
    require(binding and binding["technical"], "verify the native draft first")
    return dict(job_key=key, identity=job["identity"], receipt_sha256=binding["proof"]["receipt_sha256"],
                technical_sha256=digest(binding["technical"]), **dict.fromkeys(OWNER_FLAGS, False))


def review(q, key, document):
    required = review_fields(q, key)
    require(canonical(document) == canonical({**required, **dict.fromkeys(OWNER_FLAGS, True)}),
            "exact independent review required")
    binding = q.binding(key)
    q.mark_ready(key, _release(binding["proof"], binding["technical"]))
