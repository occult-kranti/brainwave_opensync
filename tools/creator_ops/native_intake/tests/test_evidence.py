"""Synthetic receipts and synthetic byte fingerprints. No media, subprocesses or file writes."""
import json
import unittest
from unittest.mock import patch

from opensync import evidence
from opensync.core import digest, sha

VIDEO, COVER, SOURCE = map(sha, (b'video', b'cover', b'source'))
H = sha(b'proof')


def identity(duration, kind, family, recipe):
    obj = dict(source_sha256=SOURCE, recipe_sha256=recipe, duration=duration, kind=kind, family=family)
    return dict(obj, edition_sha256=digest(obj))


def short():
    recipe = dict.fromkeys(('painter_sha256', 'adapter_sha256', 'clock_sha256', 'phase_map_sha256',
                            'raw_grid_sha256', 'opening_sha256', 'clock2_sha256'), H)
    recipe.update(taper='fade', style='Ascend Portal', motion=dict(
        measured_multiplier=2, output_fps=24, source_increments_verified=280))
    return dict(recipe, status='PRIVATE_MEDIA_QA_PASS_UNPUBLISHED', visual_review='fixture',
                video_sha256=VIDEO, actual_cover_sha256=COVER, video_bytes=5, cover_bytes=5,
                creator_ops_identity=identity(70, 'short', 'Ascend', digest(recipe)),
                actual_encoded_duration_s=70, audio_duration_s=70, display_target='1:11',
                audio_full_decode=True, video_full_decode=True, exact_video_pts=True, fps=24,
                video_frames=1680, resolution=[1080, 1920], source_sha256=SOURCE,
                original_prefix_pcm_sha256=H, tapered_pcm_sha256=H, audio_packet_sequence_hash=H,
                decoded_corr=[.9999, .9999], decoded_peak=.05, channel_delta_peak=.05,
                source_mode='binaural', local_packaging={'issues': []},
                source_signals=[dict(start_s=0, end_s=70, actual_mode='binaural', measured_peaks_hz=[150, 160])],
                frequency_windows=[dict(start_s=i*10, end_s=i*10+10, peaks_hz=[150, 160],
                                        cross_channel_dBc=[-55, -55]) for i in range(7)],
                luminance_screen=dict(frames=1680, peak_global_jump=1, peak_mean_abs_change=2,
                                      peak_large_area_fraction=.015))


def long(compact=False):
    seconds, label = (8541, '2:22:22') if compact else (4270, '1:11:11')
    pairs = seconds * 48000
    audio = dict(status='ACTUAL_FULL_NATIVE_SOURCE_PROJECTION_AAC_AND_DECODE_PASS',
                 full_decode=True, exact_original_prefix_and_suffix_preserved=True,
                 no_synthesis_or_new_vocals=True, odd_suffix_phase_adjusted=False,
                 source_sha256=SOURCE, source_corr=[.999, .999], peak=.05, decoded_channel_delta_peak=0,
                 decoded_aac_pcm_f32_sha256=H, source_original_pcm_sha256=H,
                 exact_source_projection_pcm_sha256=H, logical_pcm_pairs=pairs,
                 audio_packet_qa=dict(logical_ticks=pairs), label=label, duration_s=seconds,
                 measured_frequency_windows=[dict(start_s=t, peaks_hz=[288, 288]) for t in (45, 151, 500, 900)])
    packets = dict(frames=seconds*24, video_packet_record_sha256=H)
    q = dict(status='PRIVATE_MASTER_QA_VERIFIED_UNPUBLISHED', visual_review='fixture',
             sha256=VIDEO, cover_sha256=COVER, bytes=5, cover_bytes=5, frames=seconds*24,
             seams={'intro→body_A': .6}, encoded_seconds=seconds, display_target=label, audio=audio,
             clock=dict(encoded_seconds=seconds, target=label, exact_phase_closure_math=True,
                        visual_rate_adjustment_percent=.4, period_seconds=48))
    if compact:
        ident = identity(seconds, 'long', 'Astral Vision', H)
        ident.update(full_decode_pass=True, ffprobe_pass=True, video_sha256=VIDEO,
                     cover_sha256=COVER, bytes=5, cover_bytes=5)
        q.update(creator_ops_identity=ident, actual_cover_frame=1440, seek_select_equal=True,
                 independent_cycles_equal=True, actual_master_audio_pcm_sha256=H,
                 cycle_frames=1152, cycle_sha256=H, actual_video_decode_hash=H,
                 all_video_packet_qa=packets, source=dict(status='ACTUAL_NATIVE_PCM_PERIOD_PASS',
                 source_sha256=SOURCE, full_decoded_pcm_s32le_sha256=H, mismatched_stable_seconds=0))
    else:
        recipe = dict(clock=H, proof=H, projection=H,
                      parts=dict.fromkeys(('intro', 'body_A', 'body_B', 'outro'), H))
        q.update(creator_ops_edition=identity(seconds, 'long', 'Ascend Portal', digest(recipe))['edition_sha256'],
                 visual_recipe=recipe, source_cut=dict(source_sha256=SOURCE, projected_sha256=H),
                 decoded_motion=dict(body_sha256=H, measured_motion_ratio=2), cover_frame=1440,
                 seek_select_pixel_equal=True, video_packet_qa=packets, decode=H)
    return q


class EvidenceTests(unittest.TestCase):
    def inspect(self, obj):
        raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        def fake(path):
            data = {'test-v': b'video', 'test-c': b'cover'}[path]
            return {'bytes': len(data), 'sha256': sha(data)}
        with patch.object(evidence.Path, 'is_file', return_value=True), \
                patch.object(evidence.Path, 'is_symlink', return_value=False), \
                patch.object(evidence, 'read_small', return_value=raw), \
                patch.object(evidence, 'fingerprint', side_effect=fake):
            return evidence.inspect_media('dummy.json', 'test-v', 'test-c')

    def test_009_short(self):
        q = short()
        result = self.inspect(q)
        self.assertEqual(result, dict(q['creator_ops_identity'], aliases=[], bytes=5, cover_bytes=5,
                                     video_sha256=VIDEO, cover_sha256=COVER, review_required=True,
                                     receipt_sha256=sha(json.dumps(q).encode())))

    def test_154_preserve_historical_family(self):
        q = long()
        r = self.inspect(q)
        self.assertEqual(r['aliases'], [q['creator_ops_edition']])
        canonical = identity(4270, 'long', 'Ascend', digest(q['visual_recipe']))
        self.assertEqual(r['edition_sha256'], canonical['edition_sha256'])
        self.assertEqual(r['family'], 'Ascend')
        self.assertIs(r['review_required'], True)

    def test_143_compact_and_nested_only(self):
        q = long(True)
        self.assertEqual(self.inspect(q)['duration'], 8541)
        for key in ('bytes', 'cover_bytes', 'sha256', 'cover_sha256'):
            q.pop(key)
        self.assertEqual(self.inspect(q)['edition_sha256'], q['creator_ops_identity']['edition_sha256'])

    def test_receipt_does_not_grant_authority(self):
        q = short()
        q.update(approval=True, rights_confirmed=True, distinct_inventory_verified=True)
        bound = self.inspect(q)
        self.assertFalse({'approval', 'rights_confirmed', 'distinct_inventory_verified'} & bound.keys())

    def test_reject_bad_inputs(self):
        for q, key, value in [
            (short(), 'status', 'PENDING'), (short(), 'video_sha256', H),
            (short(), 'actual_cover_sha256', H), (short(), 'video_bytes', 6),
            (short(), 'audio_full_decode', 1), (short(), 'video_full_decode', False),
            (short(), 'raw_grid_sha256', SOURCE), (short(), 'source_sha256', VIDEO),
            (short(), 'frequency_windows', []), (short(), 'visual_review', ''),
            (long(), 'creator_ops_edition', H), (long(), 'seams', {'x': 12}),
            (long(), 'cover_frame', 0), (long(), 'cover_bytes', 50),
            (long(True), 'sha256', H), (long(True), 'actual_master_audio_pcm_sha256', SOURCE),
            (long(True), 'independent_cycles_equal', False), (long(True), 'frames', 10)
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                q[key] = value
                self.inspect(q)
        with self.assertRaisesRegex(ValueError, 'duplicate receipt key'):
            self.inspect(b'{"status":"a","status":"b"}')

    def test_reject_nested_conflicts(self):
        q = long(True)
        q['creator_ops_identity']['cover_sha256'] = H
        with self.assertRaises(ValueError):
            self.inspect(q)
        q = long()
        q['audio']['full_decode'] = False
        with self.assertRaises(ValueError):
            self.inspect(q)
        q = short()
        q['frequency_windows'][2]['peaks_hz'] = [160, 150]
        with self.assertRaises(ValueError):
            self.inspect(q)


if __name__ == '__main__':
    unittest.main()
