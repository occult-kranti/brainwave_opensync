"""Media-free unit checks; optional real production receipt validation."""
import argparse
import json
from pathlib import Path
import unittest

FLOOR=5_905_580_032
START=6_755_580_032
OLD_START=8_005_580_032


def validate_chunks(chunks, total=173, max_size=4):
    flattened=[]
    for c in chunks:
        indices=c['indices']; hashes=c['frame_hashes']
        if not 1<=len(indices)<=max_size or len(indices)!=len(hashes): raise ValueError('chunk count')
        if any(len(h)!=64 or any(x not in '0123456789abcdef' for x in h) for h in hashes): raise ValueError('sha')
        if c['minimum_system_available']<FLOOR: raise ValueError('memory floor')
        flattened.extend(indices)
    if flattened!=list(range(total)): raise ValueError('frame coverage/order')
    return sum([c['frame_hashes'] for c in chunks],[])


def validate_canary(receipt):
    if receipt['old_guard_unchanged']!=OLD_START or receipt['live_floor']!=FLOOR: raise ValueError('guard changed')
    if receipt['identical_mp4_bytes'] is not True or receipt['identical_decoded_video_and_audio'] is not True: raise ValueError('equivalence absent')
    a,b=receipt['baseline'],receipt['chunked']
    for k in ('source_raw_frames','decoded_video_framemd5_sha','decoded_audio_pcm_sha','video_sha256'):
        if a[k]!=b[k]:raise ValueError(k)
    if min(a['minimum_system_available_bytes'],b['minimum_system_available_bytes'])<FLOOR:raise ValueError('canary floor')
    return b['source_raw_frames']


def fixture():
    return [{'indices':list(range(i,min(i+4,173))), 'frame_hashes':[f'{j:064x}' for j in range(i,min(i+4,173))], 'minimum_system_available':FLOOR} for i in range(0,173,4)]


class Contract(unittest.TestCase):
    def test_exact_tail(self):
        x=fixture();self.assertEqual(len(x),44);self.assertEqual(x[-1]['indices'],[172]);self.assertEqual(len(validate_chunks(x)),173)
    def test_missing(self):
        with self.assertRaises(ValueError):validate_chunks(fixture()[:-1])
    def test_duplicate(self):
        x=fixture();x[1]['indices'][0]=3
        with self.assertRaises(ValueError):validate_chunks(x)
    def test_reordered(self):
        x=fixture();x[4],x[5]=x[5],x[4]
        with self.assertRaises(ValueError):validate_chunks(x)
    def test_guard(self):
        x=fixture();x[0]['minimum_system_available']=FLOOR-1
        with self.assertRaises(ValueError):validate_chunks(x)
    def test_corrupt_sha(self):
        x=fixture();x[0]['frame_hashes'][0]='incorrect'
        with self.assertRaises(ValueError):validate_chunks(x)
    def test_admission_margin(self):
        self.assertEqual(START-FLOOR,850_000_000);self.assertGreater(OLD_START,START)


def verify_actual(directory):
    get=lambda name:json.loads((directory/name).read_text())
    hashes=validate_chunks(get('Bounded_Production_Keyframe_Receipts.json'))
    canary=validate_canary(get('Bounded_Mux_Equivalence_Receipt.json'))
    p=get('Bounded_Keyframe_Equivalence_Receipt.json')
    assert hashes[:9]==canary and hashes[44:52]==p['baseline']['frame_hashes']
    assert [hashes[i] for i in [0,86,172]]==p['second_baseline']['frame_hashes']
    print('Actual production receipt coverage and sampled pixel equivalence PASS')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--receipt-dir',type=Path);args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Contract));assert result.wasSuccessful()
    if args.receipt_dir:verify_actual(args.receipt_dir)
