import json
import time
import unittest

import test_creator_ops as fixtures
from bridge_queue import CHANNEL, accept, reserve
from creator_ops import digest


class BridgeQueue(unittest.TestCase):
    def setUp(self):
        f = fixtures.Tests()
        f.setUp()
        self.addCleanup(f.tearDown)
        self.q = f.q
        r = f.q.row(f.k)
        self.video = f.v
        qa = dict(schema="opensync-bridge-qa-v1", kind="LONG", sourceSha256="1"*64,
                  editionHash="2"*64, rendererReceiptSha256="3"*64, videoSha256=r["video"]["sha256"],
                  coverSha256=r["cover"]["sha256"], **{"pass":True})
        f.meta.update(channel=CHANNEL, publish_at=None, tags=["oc-a-"+qa["videoSha256"],"oc-e-"+qa["editionHash"]])
        self.key = f.k = f.q.draft(f.meta, f.v, f.c)
        f.ready()
        self.kw = dict(identity=f.q.row(f.k)["identity"], envelope=json.dumps(qa).encode(),
                       drive={k:k+"0123456789" for k in ("video","cover","folder","qa")},
                       reconciled_ms=int(time.time()*1000), exclusive_clear=True)

    def test_interlock_and_private_readback(self):
        cfg = reserve(self.q, self.key, **self.kw)
        self.assertIsNone(self.q.claim(self.key,time.time()))
        with self.assertRaises(ValueError):
            reserve(self.q, self.key, **self.kw)
        receipt = dict(digest=digest(cfg), id="FakeID_0001", channel=CHANNEL, metadataExact=True,
                       privacy="private", uploadStatus="uploaded")
        for change in [dict(digest="a"*64),dict(privacy="public"),dict(channel="other"),dict(metadataExact=False)]:
            with self.assertRaises(ValueError):
                accept(self.q,self.key,receipt | change,owner_verified=True)
        accept(self.q,self.key,receipt,owner_verified=True)
        self.assertEqual(self.q.row(self.key)["state"], "ACCEPTED_PRIVATE")
        self.assertIsNone(self.q.claim(self.key,time.time()))

    def test_no_reservation_on_invalid_evidence(self):
        for change in [dict(identity="bad"),dict(exclusive_clear=False),dict(reconciled_ms=0),
                       dict(envelope=self.kw["envelope"].replace(b"true", b"false"))]:
            with self.assertRaises(ValueError):
                reserve(self.q,self.key,**(self.kw | change))
        self.video.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            reserve(self.q,self.key,**self.kw)
        self.assertEqual(self.q.row(self.key)["state"],"READY")
