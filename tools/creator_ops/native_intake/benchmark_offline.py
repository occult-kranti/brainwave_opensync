"""Count simulated requests for a fixed byte fixture. Performs no HTTP calls."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import json
from statistics import median

from opensync.core import CHUNK, Queue, tick
from tests.test_creator_ops import Fake, FakeVault, Clock


class Counter(Fake):
    reads = 0

    def verified_channel(self):
        self.reads += 1
        return super().verified_channel()


def simulate(chunks, media, cover):
    with closing(Queue(":memory:")) as q:
        meta = dict(channel="fixture", title="Local byte fixture", description="", tags=[],
                    category="22", kids=False, notify=False, publish_at=None, family="Ascend",
                    mode="equal-channel", frequency="288 Hz", duration=4270, kind="long")
        k = q.draft(meta, media, cover)
        job = q.row(k)
        # Fake data and simulated queue only. These are never native release receipts.
        q.mark_ready(k, dict(video_sha256=job["video"]["sha256"], cover_sha256=job["cover"]["sha256"],
                             full_decode_pass=True, source_verified=True, cover_visual_review=True,
                             rights_confirmed=True, distinct_inventory_verified=True))
        q.approve(k, job["identity"])
        adapter, vault, clock = Counter(meta, media.stat().st_size), FakeVault(), Clock()
        start = perf_counter()
        for n in range(1, 20):
            if tick(q, k, adapter, vault, clock, max_chunks=chunks) == "ACCEPTED_PRIVATE":
                break
        else:
            raise RuntimeError("fixture stalled")
        elapsed = perf_counter() - start
        inserts = sum(m == "POST" for m, _, _ in adapter.calls)
        probes = sum(m == "PUT" and r.startswith("bytes */") for m, _, r in adapter.calls)
        parts = len(adapter.calls) - inserts - probes
        if inserts != 1 or parts != 8 or adapter.confirmed != media.stat().st_size:
            raise RuntimeError("unexpected mock completion")
        return dict(chunks_per_tick=chunks, ticks=n, channel_checks=adapter.reads,
                    session_probes=probes, data_chunks=parts, inserts=inserts,
                    confirmed_bytes=adapter.confirmed, local_seconds=round(elapsed, 3))


def main():
    with TemporaryDirectory() as folder:
        src = Path(folder) / "synthetic.bin"
        cover = Path(folder) / "other.bin"
        cover.write_bytes(b"mock")
        with src.open("wb") as output:
            for i in range(8):
                output.write(bytes([i])*CHUNK)
        rounds = {1: [], 8: []}
        for index in range(6):
            for size in ((1, 8) if index % 2 == 0 else (8, 1)):
                rounds[size].append(simulate(size, src, cover))
        results = []
        for size, runs in rounds.items():
            timings = [r.pop("local_seconds") for r in runs]
            if not all(r == runs[0] for r in runs):
                raise RuntimeError("simulation produced inconsistent counts")
            results.append(dict(runs[0], local_seconds=timings, median_seconds=median(timings)))
        print(json.dumps({"mode": "simulated, no network", "results": results}, indent=2))


if __name__ == "__main__":
    main()
