"""Synthetic intake checks. Exercise the real receipt validator with in-memory bytes."""
import json
import unittest
from unittest.mock import patch

from opensync import evidence, intake
from tests.test_evidence import short, VIDEO, COVER


def fixture(first=237, second=183.5):
    q = short()
    q.update(source_mode="equal-channel pure tone", channel_delta_peak=0,
             caption=["237 Hz", "EQUAL-CHANNEL PURE TONE", "FICTIONAL · OPENING TONE"],
             source_signals=[], frequency_windows=[])
    for start, stop, hz in ((0, 35, first), (35, 70, second)):
        q["source_signals"].append(dict(start_s=start, end_s=stop, actual_mode=q["source_mode"],
                                        measured_peaks_hz=[hz, hz]))
        for i in range(start, stop, 10):
            q["frequency_windows"].append(dict(start_s=i, end_s=min(stop, i+10), peaks_hz=[hz, hz]))
    meta = dict(channel="UC" + "A"*22, title="237 Hz Opening Tone | Fictional Example 1:11",
                description="237 Hz → 183.5 Hz · equal channels\n#example",
                mode="equal-channel", frequency="237 Hz", duration=70, kind="short", family="Ascend")
    return q, meta


class StagedTones(unittest.TestCase):
    def prepare(self, raw, meta):
        with patch.object(evidence.Path, "is_file", return_value=True), \
                patch.object(evidence.Path, "is_symlink", return_value=False), \
                patch.object(evidence, "read_small", return_value=json.dumps(raw).encode()), \
                patch.object(evidence, "fingerprint", side_effect=[
                    dict(bytes=5, sha256=VIDEO), dict(bytes=5, sha256=COVER)]):
            return intake.prepare("qa", "video", "cover", meta)

    def test_two_verified_stages(self):
        q, meta = fixture()
        proof, _, _ = self.prepare(q, meta)
        self.assertIs(proof["review_required"], True)
        self.assertEqual(proof["edition_sha256"], q["creator_ops_identity"]["edition_sha256"])

    def test_reject_mislabeling(self):
        q, meta = fixture()
        for change in (
            dict(title="237 Hz Pure Tone 1:11"), dict(title="1237 Hz Opening Tone 1:11"),
            dict(title="237 Hz Opening Tone 1:11 | binaural"),
            dict(title="237 Hz Opening Tone 1:11 | 237 Hz throughout"),
            dict(title="237 Hz Opening Tone 2:22"), dict(mode="binaural"),
            dict(description="237 Hz · equal channels"),
            dict(description="183.5 Hz → 237 Hz · equal channels"),
            dict(description="Intro\n" + meta["description"]),
            dict(description="237 Hz → 183.5 Hz · equal channels only"),
            dict(frequency="183.5 Hz"), dict(frequency="237.001 Hz"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.prepare(q, dict(meta, **change))

    def test_require_actual_opening_caption(self):
        q, meta = fixture()
        cap = q["caption"]
        for bad in (None, [], ["183.5 Hz", *cap[1:]], [cap[0], "BINAURAL", cap[2]],
                    [*cap[:2], "FICTIONAL · STATIC TONE"]):
            with self.subTest(caption=bad), self.assertRaises(ValueError):
                self.prepare(dict(q, caption=bad), meta)

    def test_decoded_continuity_and_channel_checks(self):
        for index, change in ((0, dict(start_s=1)), (2, dict(start_s=21)),
                              (2, dict(end_s=31)), (-1, dict(end_s=69)),
                              (4, dict(peaks_hz=[183.5, 183.501])),
                              (3, dict(peaks_hz=[183.5, 183.5]))):
            q, meta = fixture()
            q["frequency_windows"][index].update(change)
            with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                self.prepare(q, meta)
        q, meta = fixture()
        del q["frequency_windows"][0]["end_s"]
        with self.assertRaises(ValueError):
            self.prepare(q, meta)

    def test_reject_mixed_or_extra_stages(self):
        q, meta = fixture()
        q["source_signals"][1]["measured_peaks_hz"][1] += 1
        with self.assertRaises(ValueError):
            self.prepare(q, meta)
        q, meta = fixture()
        stage = q["source_signals"].pop()
        q["source_signals"].extend([dict(stage, end_s=55), dict(stage, start_s=55)])
        with self.assertRaises(ValueError):
            self.prepare(q, meta)

    def test_stationary_and_nearby_tones(self):
        q, meta = fixture(second=237.00000000001)
        meta.update(title="237 Hz Pure Tone 1:11", description="")
        self.prepare(q, meta)
        q, _ = fixture(second=237.005)
        with self.assertRaises(ValueError):
            self.prepare(q, meta)
        q, _ = fixture()
        q["source_signals"] = dict(q["source_signals"][0], end_s=70)
        for window in q["frequency_windows"]:
            window["peaks_hz"] = [237, 237]
        self.prepare(q, meta)


if __name__ == "__main__":
    unittest.main()
