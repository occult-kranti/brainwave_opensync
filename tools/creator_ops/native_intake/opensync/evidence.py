"""Bind local renderer receipts to bytes, without inferring publishing authority.

The return value is input to later review. These checks neither re-decode media
nor establish who authored a receipt. Keep the original receipt for audit.
"""
import json
import math
from pathlib import Path

from .local_media import read_small
from .core import FAMILY, HEX, digest, fingerprint, require, sha

_SHORT = 'PRIVATE_MEDIA_QA_PASS_UNPUBLISHED'
_LONG = 'PRIVATE_MASTER_QA_VERIFIED_UNPUBLISHED'
_SHORT_RECIPE = ('painter_sha256', 'adapter_sha256', 'clock_sha256',
                 'phase_map_sha256', 'raw_grid_sha256', 'opening_sha256')
_HISTORICAL = {'Ascend Portal': 'Ascend'}


def _unique(items):
    result = {}
    for key, value in items:
        require(key not in result, 'duplicate receipt key: ' + key)
        result[key] = value
    return result


def _hash(value):
    require(isinstance(value, str) and HEX.fullmatch(value), 'invalid SHA256')
    return value


def _passed(obj, *keys):
    for key in keys:
        require(obj.get(key) is True, 'missing or failed QA: ' + key)


def _pair(values):
    require(isinstance(values, list) and len(values) == 2 and
            all(type(x) in (float, int) and math.isfinite(x) for x in values),
            'expected a finite stereo pair')
    return values


def _edition(source, recipe, duration, kind, stored, family=None):
    # Longpack recorded the edition digest but omitted the family field.
    # Match the recorded digest against the finite family vocabulary.
    data = dict(source_sha256=_hash(source), recipe_sha256=_hash(recipe),
                duration=duration, kind=kind)
    names = list(FAMILY) + list(_HISTORICAL)
    matches = [name for name in names if digest(dict(data, family=name)) == stored]
    require(len(matches) == 1 and (family is None or matches[0] == family),
            'edition digest does not match source, recipe, duration and family')
    data['family'] = _HISTORICAL.get(matches[0], matches[0])
    canonical = digest(data)
    return dict(data, edition_sha256=canonical,
                aliases=[] if stored == canonical else [stored])


def _identity(q, source, duration, kind, recipe=None):
    identity = q['creator_ops_identity']
    require(identity['source_sha256'] == source and identity['kind'] == kind
            and identity['duration'] == duration and identity['family'] in
            (*FAMILY, *_HISTORICAL), 'inconsistent creator identity')
    if recipe is not None:
        require(digest(recipe) == identity['recipe_sha256'], 'recipe digest mismatch')
    return _edition(source, identity['recipe_sha256'], duration, kind,
                    identity['edition_sha256'], identity['family'])


def _short(q):
    duration = q['actual_encoded_duration_s']
    require(type(duration) is int and duration in (70, 71, 141, 142), 'short duration')
    _passed(q, 'audio_full_decode', 'video_full_decode', 'exact_video_pts')
    require(q['audio_duration_s'] == duration and q['fps'] == 24 and
            q['video_frames'] == duration * 24 and q['resolution'] == [1080, 1920],
            'short timing or dimensions')
    require(min(_pair(q['decoded_corr'])) > .999 and 0 < q['decoded_peak'] < .1,
            'short source correlation or peak')
    for key in ('original_prefix_pcm_sha256', 'tapered_pcm_sha256',
                'audio_packet_sequence_hash', *_SHORT_RECIPE):
        _hash(q[key])
    require(q['local_packaging']['issues'] == [], 'unresolved packaging issues')
    stages = q['source_signals']
    if isinstance(stages, dict):
        stages = [stages]
    windows = q['frequency_windows']
    require(len(windows) >= 6 and stages, 'short frequency evidence')
    stereo = q['source_mode'] == 'binaural'
    require(stereo or q['source_mode'] == 'equal-channel pure tone', 'unknown mode')
    require(q['channel_delta_peak'] > .01 if stereo else 0 <= q['channel_delta_peak'] < 1e-6,
            'channel difference does not match mode')
    end = 0
    for stage in stages:
        require(stage['start_s'] == end and stage['end_s'] > end and
                stage['actual_mode'] == q['source_mode'], 'short source stage')
        end = stage['end_s']
        left, right = _pair(stage['measured_peaks_hz'])
        require((left != right) == stereo and min(left, right) > 0, 'source peaks')
        require(all(v is True for v in stage.get('checks', {}).values()), 'source check')
    require(end == duration, 'source coverage')
    covered = set()
    last_end = 0
    for win in windows:
        start = win['start_s']
        stop = win.get('end_s', start + 10)
        require(last_end <= start < stop <= duration, 'frequency window order')
        last_end = stop
        matches = [i for i, s in enumerate(stages) if s['start_s'] <= start and stop <= s['end_s']]
        require(len(matches) == 1, 'window outside source stage')
        covered.add(matches[0])
        expected = stages[matches[0]]['measured_peaks_hz']
        require(max(abs(a-b) for a, b in zip(_pair(win['peaks_hz']), expected)) < .05,
                'decoded short frequency differs from source')
        if stereo:
            require(max(_pair(win['cross_channel_dBc'])) < -35, 'channel leakage')
    require(len(covered) == len(stages), 'unchecked source stage')
    recipe = {key: q[key] for key in (*_SHORT_RECIPE, 'taper', 'style')}
    if 'motion' in q or 'clock2_sha256' in q:
        motion = q['motion']
        luma = q['luminance_screen']
        require(motion['measured_multiplier'] == 2 and motion['output_fps'] == 24 and
                motion['source_increments_verified'] == 4 * duration, 'short phase evidence')
        require(luma['frames'] == q['video_frames'] and 0 <= luma['peak_global_jump'] <= 8
                and 0 <= luma['peak_mean_abs_change'] <= 15 and
                0 <= luma['peak_large_area_fraction'] < .25, 'short luminance')
        recipe.update(motion=motion, clock2_sha256=_hash(q['clock2_sha256']))
    return _identity(q, q['source_sha256'], duration, 'short', recipe)


def _long(q):
    duration = q['encoded_seconds']
    audio, clock = q['audio'], q['clock']
    require(type(duration) is int and 0 < duration <= 43200 and
            duration == audio['duration_s'] == clock['encoded_seconds'] and
            q['frames'] == duration * 24 and q['display_target'] == audio['label'] == clock['target'],
            'long duration or label')
    require(audio['status'] == 'ACTUAL_FULL_NATIVE_SOURCE_PROJECTION_AAC_AND_DECODE_PASS',
            'incomplete native audio QA')
    _passed(audio, 'full_decode', 'exact_original_prefix_and_suffix_preserved',
            'no_synthesis_or_new_vocals')
    require(audio['odd_suffix_phase_adjusted'] is False and
            audio['logical_pcm_pairs'] == audio['audio_packet_qa']['logical_ticks'] == duration * 48000,
            'source preservation or audio timing')
    require(min(_pair(audio['source_corr'])) > .995 and 0 < audio['peak'] < .1,
            'long correlation or peak')
    source = _hash(audio['source_sha256'])
    projection = _hash(audio['exact_source_projection_pcm_sha256'])
    pcm = _hash(audio['source_original_pcm_sha256'])
    decoded = _hash(audio['decoded_aac_pcm_f32_sha256'])
    windows = audio['measured_frequency_windows']
    require(len(windows) >= 4, 'long frequency windows missing')
    peaks = _pair(windows[0]['peaks_hz'])
    require(min(peaks) > 0 and all(_pair(w['peaks_hz']) == peaks for w in windows),
            'inconsistent native long frequencies')
    if peaks[0] != peaks[1]:
        require(audio['decoded_channel_delta_peak'] > .01 and
                all(max(_pair(w['unintended_cross_channel_dbc'])) < -35 for w in windows),
                'long stereo check')
    else:
        require(0 <= audio['decoded_channel_delta_peak'] < 1e-6, 'long equal-channel check')
    require(q['seams'] and all(0 <= x < 12 for x in q['seams'].values()), 'long visual seams')
    if 'visual_recipe' in q:
        recipe, cut, motion = q['visual_recipe'], q['source_cut'], q['decoded_motion']
        parts = recipe['parts']
        require({'intro', 'body_A', 'body_B', 'outro'} <= parts.keys(), 'missing visual parts')
        for value in [recipe['clock'], recipe['proof'], *parts.values()]:
            _hash(value)
        require(cut.get('source_sha256', source) == source and
                projection == cut['projected_sha256'] == recipe['projection'], 'source cut mismatch')
        require(parts['body_A'] == parts['body_B'] == motion['body_sha256'] and
                motion['measured_motion_ratio'] == 2, 'long body proof')
        if 'exact_phase_closure_math' in clock:
            _passed(clock, 'exact_phase_closure_math')
            require(abs(clock['visual_rate_adjustment_percent']) <= 1, 'phase adjustment')
        else:
            require(clock['visual_multiplier'] == 2 and clock['source_sha256'] == source and
                    clock['source_pcm_sha256'] == pcm and abs(clock['fit_adjustment_pct']) <= 1,
                    'native schedule proof')
            _passed(motion, 'master_match')
        _passed(q, 'seek_select_pixel_equal')
        require(q['cover_frame'] == 1440, 'long cover frame')
        packets = q['video_packet_qa']
        _hash(q['decode'])
        result = _edition(source, digest(recipe), duration, 'long', q['creator_ops_edition'])
    else:
        # Earlier compact receipts omit the recipe body. Its recorded digest
        # can be bound to the edition, but cannot be reconstructed here.
        cert = q['source']
        require(cert['status'] == 'ACTUAL_NATIVE_PCM_PERIOD_PASS' and
                cert['mismatched_stable_seconds'] == 0 and cert['source_sha256'] == source and
                cert['full_decoded_pcm_s32le_sha256'] == pcm and
                q['actual_master_audio_pcm_sha256'] == decoded, 'native proof mismatch')
        _passed(q['creator_ops_identity'], 'full_decode_pass', 'ffprobe_pass')
        _passed(q, 'independent_cycles_equal', 'seek_select_equal')
        _passed(clock, 'exact_phase_closure_math')
        require(q['actual_cover_frame'] == 1440 and q['cycle_frames'] == clock['period_seconds'] * 24,
                'legacy cover or cycle mismatch')
        _hash(q['cycle_sha256'])
        _hash(q['actual_video_decode_hash'])
        packets = q['all_video_packet_qa']
        result = _identity(q, source, duration, 'long')
    require(packets['frames'] == q['frames'], 'video packet count')
    _hash(packets['video_packet_record_sha256'])
    return result


def _media(q, video_path, cover_path, fingerprints):
    result = {}
    identity = q.get('creator_ops_identity', {})
    for path, hashes, sizes, dest, count in (
        (video_path, ('sha256', 'video_sha256'), ('bytes', 'video_bytes'), 'video_sha256', 'bytes'),
        (cover_path, ('cover_sha256', 'actual_cover_sha256'), ('cover_bytes',), 'cover_sha256', 'cover_bytes'),
    ):
        supplied = [obj[k] for obj in (q, identity) for k in hashes if k in obj]
        lengths = [obj[k] for obj in (q, identity) for k in sizes if k in obj]
        require(supplied and lengths and all(_hash(x) == supplied[0] for x in supplied)
                and all(type(x) is int and x == lengths[0] for x in lengths),
                'missing or inconsistent media identity')
        actual = fingerprint(path)
        fingerprints.append(actual)
        require(actual['sha256'] == supplied[0] and actual['bytes'] == lengths[0],
                dest + ' or length does not match file')
        result[dest], result[count] = actual['sha256'], actual['bytes']
    return result


def inspect_bound(receipt_path, video_path, cover_path):
    """Validate recognized private QA formats. Never grant rights or queue approval."""
    path = Path(receipt_path)
    require(path.is_file() and not path.is_symlink(), 'regular receipt file required')
    raw = read_small(path)
    try:
        q = json.loads(raw, object_pairs_hook=_unique)
        json.dumps(q, allow_nan=False)
        require(isinstance(q, dict) and q.get('status') in (_SHORT, _LONG), 'unsupported QA status')
        require(isinstance(q.get('visual_review'), str) and q['visual_review'].strip(),
                'missing visual review record')
        result = _short(q) if q['status'] == _SHORT else _long(q)
        fingerprints = []
        result.update(_media(q, video_path, cover_path, fingerprints))
        return dict(result, receipt_sha256=sha(raw), review_required=True), q, fingerprints
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as exc:
        raise ValueError('invalid or incomplete native receipt: ' + str(exc)) from exc


def inspect_media(receipt_path, video_path, cover_path):
    """Validate recognized private QA formats. Never grant rights or queue approval."""
    return inspect_bound(receipt_path, video_path, cover_path)[0]
