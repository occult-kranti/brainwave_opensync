# Offline scheduler / production bottleneck review

**Scope:** additive, non-deployed Python 3.12 stdlib prototype for the audio-native visual publishing pipeline. It performs no live publishing, OAuth, file deletion, or giant rendering. No actual user account or media identifiers are included. Existing queue and live upload remain owned by their current publisher.

## Critical findings

1. **The longest render is no longer the biggest bottleneck.** Exact repeatable visual GOPs plus continuous original audio and an individually proved terminal fade permit compact preparation. The actual cutdown receipts use independent full stream SHA sweeps, separate direct full audio/video decode and exact timing. A single long direct-video check still takes roughly 30 minutes. Do not rerender or rerun full proof merely because a worker restarted; recheck exact input identities and retain the proof.
2. **Disk admission is the next gate.** Existing `full_gate.py` checks 8 GiB disk and 3 GiB RAM periodically, but independent workers do not reserve from the same budget. One local audit snapshot had about 18.5 GB free. A 13.76 GB logical master requires at least 22.35 GB free with that floor, or 36.11 GB if a browser stages another whole copy. A 12.38 GB master similarly requires 20.97 GB or 33.36 GB. Neither fit at that snapshot. Actual browser staging cost is not proved; use measured conservative high-water estimates. No production materialization while an active upload may consume space.
3. **Lease expiry alone must not start another worker.** There is no evidence of process termination from a timeout; stale completion is fenced and resources are held until the supervisor confirms the exact worker has stopped. An upload timeout is a separate uncertain remote operation, never permission to issue another insert. Keep the session and original until authoritative reconciliation.
4. **Release-state conflation is unsafe.** Exact offline proof, transferable file/path, accepted private upload, transfer complete/processing, actual HD + notice + cover checks, scheduled, and observed Public are separate. A scheduled time passing is not evidence. No public transitions except fresh exact-ID observation. Owner retry approval is specific to a confirmed terminal, unpublished transfer.
5. **Cache only verified identity.** Source key binds original source hash and stage-program hash. Job identity also binds visual, layout, format, duration and native audio mode; retry and prior-public duplicate requests must resolve to the same job. A crop-derived Short needs an actual geometry, native stereo timing, distinctness and measured-faster proof. Exact loop proof is only reusable with the corresponding source/program/visual hashes. A changed palette/visual/source stage requests different evidence.

## Pipeline

`PLANNED → RENDERING → RENDERED → VERIFYING → OFFLINE_CERTIFIED → PACKAGING → READY → UPLOADING → ACCEPTED → PROCESSING → RELEASE_READY → SCHEDULED → PUBLIC`

Verified directly transferable output can skip packaging only with its exact source/asset proof. A worker failure before acceptance returns to its stage only if the process is known stopped; expired local claims enter `RECONCILE_LOCAL`. Uncertain uploads hold in `RECONCILE`. Accepted upload holds resource reservation until actual completion is observed. A retired remote ID cannot be reused. Terminal retry requires explicit owner approval plus fresh terminal observation and preserved original SHA. These transitions are offline bookkeeping, not actual platform operations.

SQLite WAL and `BEGIN IMMEDIATE` serialize admission, not media work, with per-stage leases and unique keys. Run on one local filesystem/host. Default max render workers 2; verify 1; package 1; upload 1; global CPU reservation 6. These are **initial limits**, not automatic authorization to start workers. Adjust using fresh CPU affinity, actual available memory/disk, measured stage high-water, independently running work, and active uploader. Separate wall clocks must be synchronized with the scheduler; capture fresh resources immediately before each claim. Reconcile after computer restart before taking more jobs; the DB is not a process supervisor.

Long targets for new work: 2:22:22, 3:33:33, 4:44:44, 5:55:55. Previously approved six cutdowns are separately marked. Shorts: 1:11 / 2:22 only; encoded duration can be one second less to match platform display. Longest eligible long first, then short, with resource fit constraints. No generic 120-second loop assumption.

## Run locally in this directory

```bash
python -m unittest -v
python benchmark.py
python audit_receipts.py /authorized/path/to/cutdown_planner
```

The receipt auditor hashes only existing small proof JSON and validates expected duration, stream byte identity, frame count, decoded PCM pair count and independent-reference agreement. It does not decode media or claim cryptographically authenticated provenance of arbitrary receipt JSON. It produces read-only states: stream verified, stream/audio verified, offline A/V certified or hold. It does not promote to READY; the exact cover and actual authorized transferable asset are another gate.

The DB receipt API similarly checks semantic bindings and SHA-shaped identifiers, **not the authenticity of caller-supplied proof**. Deploy only behind designated file/media/platform verifiers that produce content-addressed receipts from actual observations. Store canonical source objects/recovery proof and local DB privately; do not commit user file IDs, raw session URLs, OAuth tokens, private paths, personal metadata or exact live transfer identifiers. Keep the existing uploader's explicit authorization and rate limits. No use of an API to evade Studio limits.

## Verification and limits

The independent test suite exercises contention, duplicates, source/format/portrait gate, stale fences, bounded failures, uncertain upload reconciliation, exact identity, scheduling/public observation, and terminal retry. Synthetic 180-job workload with four duplicate submissions each stores 180 jobs (540 duplicate requests suppressed), admits only two of 64 racing claims under an example 4-CPU capacity, and rejects stale completions after confirmed termination. Timings in benchmark output are manifest only, not media throughput or live integration.

A real receipt readback independently validated the completed 10:10:10 offline full A/V state and the 9:09:09 stream/audio state while video QA was in progress. No fresh full decode was performed here; no uploaded or public inference. Local resource measurements are point-in-time snapshots, not durable quotas.

Primary documentation:
- [SQLite WAL, local-host constraint](https://www.sqlite.org/wal.html)
- [SQLite transactions, immediate write admission](https://www.sqlite.org/lang_transaction.html)
- [YouTube official resumable upload protocol](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol)

## Integration order

1. Run read-only reconciliation against current proof and observed platform ledger, preserving exact IDs and private source archive. Do not import unobserved Public states.
2. Run manifest-only shadow mode while the current publisher is active. Compare sorted picks and reservations against actual human-reviewed queue. Do not start a second uploader.
3. Bind source verification, renderer/FFmpeg subprocess lifecycle, full proof adapter, actual materialization/authorized transport and official platform observation adapters. Keep DB local and separate from the public repository.
4. Use a small bounded test asset and failure cases (disk floor, stale process, expired authorization, unknown acceptance, duplicated source, out-of-order visibility). No live test upload unless independently authorized. Adopt one stage at a time after observed results.
