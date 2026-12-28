"""Owner queue integration with synthetic input, fake API and temporary databases."""
import concurrent.futures
import json
from contextlib import closing
import pathlib
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from opensync.__main__ import run
from opensync.core import Queue, sha, tick
from opensync.intake import editions, review, review_fields, verify, OWNER_FLAGS
from opensync.official_adapter import Budget, LiveAdapter, SessionVault
from tests.test_evidence import long
from tests.test_official_adapter import HTTP, Store, Credential, Clock, C, V


def fake_probe(job, receipt, **opts):
    assert opts["release_evidence"] is False and opts["native"] is True
    return dict(receipt, native_probe_pass=True, release_evidence_gate=False,
                full_decode_pass=True, source_verified=True, decoded_video_frames=102480,
                ffprobe_streams={"fps": 24, "frames": 102480, "decoded_frames": 102480})


class Intake(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.d = pathlib.Path(directory.name)
        self.db = self.d / "local.db"
        self.q = Queue(self.db)
        self.addCleanup(self.q.close)
        self.v, self.c = self.d / "v.mp4", self.d / "c.jpg"
        self.v.write_bytes(b"video")
        self.c.write_bytes(b"cover")
        self.r, self.m = self.d / "qa.json", self.d / "meta.json"
        self.raw = long()
        self.r.write_text(json.dumps(self.raw))
        self.meta = dict(channel=C, title="288 Hz Test 1:11:11", description="", tags=[],
                         category="22", kids=False, notify=False, publish_at=None,
                         family="Ascend", mode="equal-channel", frequency="288 Hz",
                         duration=4270, kind="long")
        self.m.write_text(json.dumps(self.meta))

    def stage(self, **changes):
        return self.q.draft(dict(self.meta, **changes), self.v, self.c, receipt=self.r)

    def verified(self):
        key = self.stage()
        with patch("opensync.intake.renderer_qa.probe", side_effect=fake_probe):
            verify(self.q, key)
        return key

    def approved(self):
        key = self.verified()
        review(self.q, key, dict(review_fields(self.q, key), **dict.fromkeys(OWNER_FLAGS, True)))
        self.q.approve(key, self.q.row(key)["identity"])
        return key

    def test_offline_roundtrip(self):
        info = run(["inspect", self.r.as_posix(), str(self.v), str(self.c)])
        result = run(["stage", "--db", str(self.db), str(self.m), str(self.r), str(self.v), str(self.c)])
        self.assertEqual(info, result["proof"])
        self.assertEqual(self.stage(), result["key"])
        self.assertFalse(result["approved"])
        self.assertEqual(len(run(["list", "--db", str(self.db)])), 1)
        self.assertEqual(result["state"], "DRAFT")
        self.assertEqual(len(editions(info)), 2)

    def test_conflicting_source_labels(self):
        for change in (dict(family="Astral Vision"), dict(duration=8541), dict(mode="binaural"),
                       dict(frequency="290 Hz", title="290 Hz 1:11:11"),
                       dict(title="288 Hz 2:22:22"), dict(title="1288 Hz 1:11:11"),
                       dict(title="288 Hz binaural 1:11:11"), dict(channel="no channel")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.stage(**change)
        self.assertEqual(self.q.c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 0)

    def test_second_export_rolls_back_atomically(self):
        self.stage()
        self.v.write_bytes(b"other")
        self.raw["sha256"] = sha(b"other")
        self.r.write_text(json.dumps(self.raw))
        with self.assertRaisesRegex(ValueError, "already staged"):
            self.stage()
        self.assertEqual(self.q.c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 1)
        self.assertIsNotNone(self.stage(channel="UC"+"z"*22))

    def test_concurrent_distinct_files_one_slot(self):
        other = self.d / "other.mp4"
        other.write_bytes(b"other")
        other_r = self.d / "other.json"
        other_r.write_text(json.dumps(dict(self.raw, sha256=sha(b"other"))))
        def attempt(paths):
            with closing(Queue(self.db)) as q:
                try:
                    return q.draft(self.meta, paths[0], self.c, receipt=paths[1])
                except ValueError as exc:
                    self.assertIn("already staged", str(exc))
                    return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(attempt, [(self.v, self.r), (other, other_r)]))
        self.assertEqual(sum(bool(x) for x in result), 1)
        self.assertEqual(self.q.c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 1)

    def test_changed_receipt_and_review_hold(self):
        k = self.verified()
        fields = review_fields(self.q, k)
        self.assertFalse(any(fields[n] for n in OWNER_FLAGS))
        with self.assertRaises(ValueError):
            review(self.q, k, fields)
        with self.assertRaises(ValueError):
            review(self.q, k, dict(fields, **dict.fromkeys(OWNER_FLAGS, True), technical_sha256="0"*64))
        self.r.write_text(json.dumps(dict(self.raw, visual_review="second review")))
        with self.assertRaises(ValueError):
            self.stage()
        self.assertEqual(self.q.row(k)["state"], "DRAFT")

    def test_technical_receipt_is_never_an_approval(self):
        k = self.verified()
        proof = self.q.binding(k)["technical"]
        with self.assertRaises(ValueError):
            self.q.mark_ready(k, dict(proof, **dict.fromkeys(OWNER_FLAGS, True)))
        with self.assertRaises(ValueError):
            self.q.mark_ready(k, dict(proof, **dict.fromkeys(OWNER_FLAGS, True),
                                      release_evidence_gate=True))
        with self.assertRaises(ValueError):
            self.q.approve(k, self.q.row(k)["identity"])

    def test_exact_review_is_separate_from_approval(self):
        k = self.verified()
        review(self.q, k, dict(review_fields(self.q, k), **dict.fromkeys(OWNER_FLAGS, True)))
        self.assertEqual(self.q.row(k)["state"], "READY")
        with self.assertRaisesRegex(ValueError, "approval missing"):
            self.q.claim(k, 1000)
        self.q.approve(k, self.q.row(k)["identity"])
        self.assertIsNotNone(self.q.claim(k, 1000))

    def test_legacy_inventory_match_held_without_post(self):
        key = self.approved()
        clock = Clock()
        vault = SessionVault(self.q, Store())
        budget = Budget(self.q, dict(upload=10, other=100, analytics=0, session=40), clock)
        approval = dict(approved=True, job_key=key, identity=self.q.row(key)["identity"],
                        channel=C, issued_at=1000, expires_at=1200, actual_channel_quota_verified=True,
                        exclusive_channel_owner_verified=True, operations=["read", "upload"])
        previous = dict(artifact_sha256=sha(b"prior export"), title="old",
                        edition_sha256=self.raw["creator_ops_edition"], actual_identity_verified=True)
        inventory = dict(channel=C, observed_at=1000, complete_review=True, entries={V: previous})
        http = HTTP(self.meta, 5, "duplicate")
        a = LiveAdapter(self.q, key, approval, Credential(), budget, http, inventory, vault, clock)
        self.assertEqual(tick(self.q, key, a, vault, clock), "RECONCILE")
        self.assertEqual(self.q.row(key)["reason"], "inventory incomplete/duplicate")
        self.assertTrue(http.calls and all(method == "GET" for method, _ in http.calls))

    def test_read_only_receipt_conflict(self):
        with self.assertRaisesRegex(ValueError, "duplicate keys"):
            self.m.write_text('{"kids": true, "kids": false}')
            run(["stage","--db",str(self.db),str(self.m),str(self.r),str(self.v),str(self.c)])

    def test_metadata_edit_holds_before_claim(self):
        k = self.approved()
        self.q.c.execute("UPDATE jobs SET meta=? WHERE key=?",
                         (json.dumps(dict(self.meta, notify=True)), k))
        with self.assertRaisesRegex(ValueError, "identity"):
            self.q.claim(k, 1000)

    def test_failed_probe_keeps_unverified_draft(self):
        k = self.stage()
        with patch("opensync.intake.renderer_qa.probe", side_effect=ValueError("decode incomplete")):
            with self.assertRaises(ValueError):
                verify(self.q, k)
        self.assertIsNone(self.q.binding(k)["technical"])
        self.assertEqual(self.q.row(k)["state"], "DRAFT")

    def test_cleanup_of_private_test_queue_cascades(self):
        self.verified()
        self.q.delete_owner_queue(C, SessionVault(self.q, Store()))
        self.assertEqual(self.q.c.execute("SELECT COUNT(*) FROM native_bindings").fetchone()[0], 0)
        self.assertTrue(self.v.exists() and self.c.exists())

    def test_held_draft_uses_no_keyring_or_network(self):
        from opensync import live_ops
        key = self.verified()
        cmd = ["live_ops", "--db", str(self.db), "--job", key, "--live",
               "--approval", "fixture", "--config", "fixture", "upload"]
        with patch("sys.argv", cmd), patch.object(live_ops, "KeyringStore") as vault, \
             patch.object(live_ops, "SecureHTTP") as http:
            with self.assertRaisesRegex(ValueError, "approved native job required"):
                live_ops.main()
            http.assert_not_called()
            vault.assert_not_called()

    def test_chunks_need_separate_per_invocation_limit(self):
        from opensync import live_ops
        key = self.approved()
        cfg, approval = self.d/"cfg.json", self.d/"approval.json"
        cfg.write_text(json.dumps(dict(channel=C)))
        fields = dict(channel=C, approved=True, job_key=key, identity=self.q.row(key)["identity"],
                      issued_at=1000, expires_at=1350, actual_channel_quota_verified=True,
                      exclusive_channel_owner_verified=True, operations=["read","upload"])
        approval.write_text(json.dumps(fields))
        cmd = ["live_ops", "--db", str(self.db), "--job", key, "--live", "--chunks", "8",
               "--approval", str(approval), "--config", str(cfg), "--provenance", "dummy", "upload"]
        with patch("sys.argv", cmd), patch("opensync.live_ops.time.time", return_value=1002), \
             patch.object(live_ops, "KeyringStore") as vault, patch.object(live_ops, "SecureHTTP") as http:
            with self.assertRaisesRegex(ValueError, "batch size exceeds"):
                live_ops.main()
            http.assert_not_called()
            vault.assert_not_called()
