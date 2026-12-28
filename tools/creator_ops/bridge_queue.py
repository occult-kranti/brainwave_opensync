"""Local, single-job handoff. No network, credentials or implicit approval."""
import json
import re
import time

from creator_ops import HEX, VID, approval_identity, digest, fingerprint, require, sha

CHANNEL = "UCm0mv4hgDkccJnxmzWqUQPw"


def reserve(q, key, *, identity, drive, envelope, reconciled_ms, exclusive_clear):
    """Return OC_CONFIG only after taking this job out of direct dispatch.

    exclusive_clear attests to fresh external route, quota and session checks.
    envelope must be the exact reviewed JSON bytes staged in Drive.
    """
    row = q.row(key)
    m = row["meta"]
    require(row["state"] == "READY" and row["approval"] == identity == row["identity"]
            and identity == approval_identity(m, row["video"], row["cover"]) and row["qa"]
            and not row["remote_id"] and not row["confirmed"] and not row["sent_end"],
            "exact approved unused job required")
    require(m["channel"] == CHANNEL and m["publish_at"] is None and m["category"] == "22"
            and m["notify"] is False, "private bridge destination mismatch")
    require(exclusive_clear is True and type(reconciled_ms) is int
            and 0 <= time.time()*1000 - reconciled_ms <= 300000, "fresh exclusive reconciliation required")
    require(set(drive) == {"folder", "video", "cover", "qa"} and len(set(drive.values())) == 4
            and all(re.fullmatch(r"[A-Za-z0-9_-]{10,128}", i) for i in drive.values()), "distinct Drive IDs required")
    require(isinstance(envelope, bytes) and 0 < len(envelope) <= 1048576
            and 0 < row["cover"]["bytes"] <= 2097152, "artifact size")
    qa = json.loads(envelope.decode("utf8"))
    require(qa["schema"] == "opensync-bridge-qa-v1" and qa["pass"] is True
            and qa["kind"] == m["kind"].upper()
            and all(HEX.fullmatch(qa[k]) for k in ("sourceSha256","editionHash","rendererReceiptSha256"))
            and all(qa[k+"Sha256"] == row[k]["sha256"] for k in ("video","cover")), "QA mismatch")
    require("oc-a-"+qa["videoSha256"] in m["tags"] and "oc-e-"+qa["editionHash"] in m["tags"],
            "markers missing from approved tags")
    cfg = dict(channel=CHANNEL, folder=drive["folder"], sourceHash=qa["sourceSha256"],
               editionHash=qa["editionHash"], reconciled=True, reconciledAt=reconciled_ms,
               rightsApproved=True, qaApproved=True, kind=qa["kind"], destination="PRIVATE_ONLY",
               metadata=dict(title=m["title"], description=m["description"], tags=m["tags"], madeForKids=m["kids"]),
               qa=dict(id=drive["qa"], sha256=sha(envelope), size=len(envelope)))
    for name, path in (("video","vp"), ("cover","cp")):
        f = row[name]
        require(fingerprint(row[path]) == f, "source changed")
        cfg[name] = dict(id=drive[name], sha256=f["sha256"], size=f["bytes"])
    # Reuse the channel-wide lease and unresolved-transfer interlock.
    tok = q.claim(key, time.time())
    require(tok, "job or channel busy")
    try:
        current = q.lease_row(key, tok, time.time())
        require(current["state"] == "READY" and current["identity"] == identity
                and current["qa"] == row["qa"] and time.time()*1000 - reconciled_ms <= 300000,
                "job or reconciliation changed")
        q.save(key, tok, time.time(), state="RECONCILE", reason="bridge:"+digest(cfg))
    finally:
        q.release(key, tok)
    return cfg


def accept(q, key, receipt, *, owner_verified):
    """Manually reconcile the exact private readback. Never grant publish authority."""
    with q.atomic():
        row = q.row(key)
        require(owner_verified is True and row["state"] == "RECONCILE" and not row["token"]
                and not row["remote_id"] and row["meta"]["channel"] == CHANNEL
                and row["approval"] == row["identity"] and HEX.fullmatch(receipt["digest"])
                and row["reason"] == "bridge:"+receipt["digest"], "unmatched reservation")
        require(not q.c.execute("SELECT 1 FROM channel_hold WHERE channel=?", (CHANNEL,)).fetchone(),
                "channel held")
        require(VID.fullmatch(receipt["id"]) and receipt["channel"] == CHANNEL
                and receipt["metadataExact"] is True and receipt["privacy"] == "private"
                and receipt["uploadStatus"] in ("uploaded","processed")
                and receipt.get("processing") in (None,"processing","succeeded"), "private readback required")
        q.c.execute("UPDATE jobs SET state='ACCEPTED_PRIVATE', remote_id=?, confirmed=?, observed=?, reason=NULL WHERE key=?",
                    (receipt["id"], row["video"]["bytes"], time.time(), key))
