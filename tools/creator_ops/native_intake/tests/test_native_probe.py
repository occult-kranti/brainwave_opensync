"""Native probe contract tests. Both media reads and tool invocations are mocks."""
import copy
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, patch

from opensync.core import Queue, digest
from opensync.renderer_qa import probe, renderer_receipt

RELEASE = ("rights_confirmed", "distinct_inventory_verified", "cover_visual_review")
RENDER = ("native_audio_verified", "source_window_verified", "visual_phase_verified")


class NativeProbeTests(unittest.TestCase):
    def setUp(self):
        self.files = {str(Path(name).absolute()): {"sha256": char*64, "bytes": 10}
                      for name, char in (("fixture.mp4", "a"), ("cover.jpg", "b"))}
        self.hashes = self.enterContext(patch("opensync.renderer_qa.fingerprint",
                                             side_effect=self.files.__getitem__))
        self.q = Queue(":memory:")
        self.addCleanup(self.q.close)
        self.fixture("long", 4270)

    def fixture(self, kind, seconds):
        meta = dict(channel="UC"+"x"*22, title="Technical check", description="", tags=[],
                    category="22", kids=False, notify=False, publish_at=None, family="Ascend",
                    mode="equal-channel", frequency="312 Hz", duration=seconds, kind=kind)
        video, cover = self.files
        # Model distinct video bytes when changing the fixture's geometry.
        self.files[video]["sha256"] = digest([kind, seconds])
        with patch("opensync.core.fingerprint", side_effect=self.files.__getitem__):
            self.job = self.q.row(self.q.draft(meta, video, cover))
        identity = dict(source_sha256="c"*64, recipe_sha256="d"*64, duration=seconds,
                        family="Ascend", kind=kind)
        self.receipt = dict(job_key=self.job["key"], video_sha256=self.job["video"]["sha256"],
                            cover_sha256=self.job["cover"]["sha256"], source_sha256="c"*64,
                            recipe_sha256="d"*64, edition_sha256=digest(identity),
                            **dict.fromkeys(RELEASE + RENDER, True))
        self.frames = seconds*24
        width, height = (1920, 1080) if kind == "long" else (1080, 1920)
        self.fmt = dict(duration=f"{seconds}.000000", start_time="0.000000")
        self.video = dict(self.fmt, codec_type="video", width=width, height=height,
                          codec_name="h264", avg_frame_rate="24/1", r_frame_rate="24/1",
                          nb_frames=str(self.frames), time_base="1/24000", start_pts=0,
                          duration_ts=seconds*24000)
        self.audio = dict(self.fmt, codec_type="audio", codec_name="aac", sample_rate="48000",
                          channels=2, channel_layout="stereo", time_base="1/48000",
                          start_pts=0, duration_ts=seconds*48000)
        self.progress = (f"frame=  12\nfps=20\nprogress=continue\nframe={self.frames}\n"
                         "dup_frames=0\ndrop_frames=0\nprogress=end\n").encode()

    def check(self, *, native=True, video=None, audio=None, fmt=None, progress=None,
              receipt=None, job=None, **kwargs):
        data = {"streams": [self.video if video is None else video,
                            self.audio if audio is None else audio],
                "format": self.fmt if fmt is None else fmt}
        self.run_mock = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, json.dumps(data)),
            subprocess.CompletedProcess([], 0, self.progress if progress is None else progress),
        ])
        return probe(self.job if job is None else job, self.receipt if receipt is None else receipt,
                     run=self.run_mock, native=native, **kwargs)

    def test_complete_decode_and_commands(self):
        result = self.check(timeout=16, decode_timeout=793)
        self.assertTrue(result["native_probe_pass"])
        self.assertEqual(result["decoded_video_frames"], 102480)
        self.assertEqual(result["ffprobe_streams"]["fps"], 24)
        self.assertEqual(result["ffprobe_streams"]["decoded_frames"], 102480)
        self.assertEqual(self.hashes.call_count, 4)
        self.assertEqual(self.run_mock.call_count, 2)
        for call, tool, timeout in zip(self.run_mock.call_args_list, ["ffprobe", "ffmpeg"], [16, 793]):
            cmd = call.args[0]
            self.assertEqual(cmd[0], tool)
            self.assertTrue(call.kwargs["check"])
            self.assertEqual(call.kwargs["timeout"], timeout)
            idx = cmd.index("-i")
            self.assertEqual(cmd[idx+1], self.job["vp"])
            for flag, value in [("-f", "mov"), ("-protocol_whitelist", "file"),
                                ("-enable_drefs", "0"), ("-threads", "1")]:
                self.assertLess(cmd.index(flag), idx)
                self.assertEqual(cmd[cmd.index(flag)+1], value)
        self.assertEqual([cmd[i+1] for i, x in enumerate(cmd) if x == "-map"], ["0:v:0", "0:a:0"])
        self.assertEqual(cmd[cmd.index("-progress")+1], "pipe:1")
        self.assertEqual(cmd[cmd.index("-fps_mode:v")+1], "passthrough")
        self.assertEqual(cmd[-3:], ["-f", "null", "-"])
        self.assertIn("-xerror", cmd)
        self.assertEqual(cmd[cmd.index("-abort_on")+1], "empty_output_stream")
        self.assertIn("-noautorotate", cmd)
        self.assertFalse(set(cmd) & {"-t", "-to", "-ss", "-frames:v", "-shortest"})

    def test_short_counts(self):
        for seconds in (70, 141):
            with self.subTest(seconds=seconds):
                self.fixture("short", seconds)
                self.assertEqual(self.check()["decoded_video_frames"], seconds*24)
                with self.assertRaises(ValueError):
                    self.check(video=dict(self.video, width=2160, height=3840))

    def test_rejects_wrong_metadata_before_decode(self):
        for key, bad in [
            ("video", dict(width=3840, height=2160)), ("video", dict(codec_name="hevc")),
            ("video", dict(avg_frame_rate="24000/1001")), ("video", dict(r_frame_rate="30/1")),
            ("video", dict(avg_frame_rate="24/0")), ("video", dict(nb_frames="102479")),
            ("video", dict(nb_frames=None)), ("video", dict(duration="4269.999999")),
            ("video", dict(duration_ts=102480001)), ("video", dict(start_pts=1)),
            ("video", dict(start_time="0.000001")), ("video", dict(disposition={"attached_pic":1})),
            ("video", dict(tags={"rotate":"90"})), ("video", dict(tags={"ROTATE":"180"})),
            ("video", dict(side_data_list=[{"side_data_type":"Display Matrix","rotation":-90}])),
            ("audio", dict(duration="4270.001")), ("audio", dict(duration_ts=204959999)),
            ("audio", dict(start_time="-0.000001")), ("audio", dict(start_pts=-1024)),
            ("audio", dict(sample_rate="44100")), ("audio", dict(channels=1)),
            ("audio", dict(channel_layout="mono")), ("audio", dict(codec_name="opus")),
            ("fmt", dict(duration="4270.01")), ("fmt", dict(start_time="0.001")),
        ]:
            with self.subTest(key=key, bad=bad):
                with self.assertRaises(ValueError):
                    self.check(**{key: dict(getattr(self, key), **bad)})
                self.assertEqual(self.run_mock.call_count, 1)

    def test_missing_track_start_or_duration(self):
        for key in ("audio", "video"):
            for field in ("duration", "start_time"):
                value = getattr(self, key).copy()
                value.pop(field)
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    self.check(**{key:value})

    def test_incomplete_or_invalid_progress(self):
        for progress in ("", "frame=102480\n", "progress=end", "frame=102480\nprogress=continue",
                         "frame=102480\nprogress=continue\nprogress=end",
                         "frame=102479\nprogress=end", "frame=102481\nprogress=end",
                         "frame=102480\ndup_frames=1\nprogress=end",
                         "frame=102480\ndrop_frames=3\nprogress=end",
                         "frame=102480\nprogress=end\nframe=1\nprogress=end",
                         "frame=1\nframe=102480\nprogress=end"):
            with self.subTest(progress=progress), self.assertRaises(ValueError):
                self.check(progress=progress)

    def test_failed_decoder_and_timeout_do_not_return_a_receipt(self):
        data = json.dumps(dict(streams=[self.video, self.audio], format=self.fmt))
        for failure in (subprocess.TimeoutExpired("ffmpeg", 1),
                        subprocess.CalledProcessError(1, "ffmpeg")):
            runner = Mock(side_effect=[subprocess.CompletedProcess([], 0, data), failure])
            with self.subTest(failure=failure), self.assertRaises(type(failure)):
                probe(self.job, self.receipt, native=True, run=runner, decode_timeout=1)
            self.assertEqual(runner.call_count, 2)

    def test_technical_only_cannot_leak_release_approval(self):
        original = copy.deepcopy(self.receipt)
        for native in (False, True):
            result = self.check(native=native, release_evidence=False)
            self.assertFalse(result["release_evidence_gate"])
            self.assertTrue(result["review_required"])
            self.assertTrue(result["full_decode_pass"])
            for k in RELEASE:
                self.assertIs(result[k], False)
            with self.assertRaises(ValueError):
                self.q.mark_ready(self.job["key"], result)
        direct = renderer_receipt(self.receipt, self.job, self.job["video"], self.job["cover"],
                                  release_evidence=False)
        self.assertTrue(all(direct[k] is False for k in RELEASE))
        self.assertEqual(original, self.receipt)
        self.assertEqual(self.q.row(self.job["key"])["state"], "DRAFT")

    def test_original_contract_still_required(self):
        for key in RELEASE + RENDER + ("edition_sha256", "job_key", "video_sha256", "cover_sha256"):
            with self.subTest(key=key):
                invalid = dict(self.receipt, **{key: False})
                with self.assertRaises(ValueError):
                    self.check(receipt=invalid)
                self.run_mock.assert_not_called()
                if key not in RELEASE:
                    with self.assertRaises(ValueError):
                        self.check(receipt=invalid, release_evidence=False)

    def test_nonlocal_input_and_limits_fail_closed(self):
        for path in ("https://fixture.invalid/file", "file:///tmp/fixture", "pipe:0",
                     "concat:a|b", "-", "//remote/path", "\\\\remote\\file"):
            for key in ("vp", "cp"):
                with self.subTest(path=path, key=key), self.assertRaises(ValueError):
                    self.check(job=dict(self.job, **{key:path}))
                self.run_mock.assert_not_called()
        for bad in (dict(timeout=0), dict(timeout=float("nan")), dict(timeout=True),
                    dict(decode_timeout=float("inf")), dict(decode_timeout=43201),
                    dict(native=1), dict(release_evidence="yes")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.check(**bad)
            self.run_mock.assert_not_called()

    def test_fingerprint_change_after_decode(self):
        self.hashes.side_effect = [self.job["video"], self.job["cover"], self.job["video"],
                                   dict(self.job["cover"], sha256="0"*64)]
        with self.assertRaisesRegex(ValueError, "changed during QA"):
            self.check()

    def test_generic_contract_with_no_native_progress(self):
        # Existing non-native probes permit a different frame rate and the old
        # 150 ms container tolerance. Untrusted native counters must not leak.
        receipt = dict(self.receipt, native_probe_pass=True, decoded_video_frames=123)
        result = self.check(native=False, progress="", receipt=receipt,
                            video=dict(self.video, avg_frame_rate="1/1", width=3840, height=2160),
                            fmt=dict(duration="4270.10"))
        self.assertTrue(result["full_decode_pass"])
        self.assertFalse(result["native_probe_pass"])
        self.assertNotIn("decoded_video_frames", result)


if __name__ == "__main__":
    unittest.main()
