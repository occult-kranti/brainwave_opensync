# Exact checkpoint claim + measured remaining-growth admission

Source-only isolated prototype; no live worker, render, cleanup, transfer, credentials, publication or account changes. This is additive to the existing production scheduler, never an independent production scheduler.

## Two measurable bottlenecks corrected

### 1. Per-device remaining-growth admission

Existing scheduler subtracts total active peak reservations from a current free-space sample, even when those workers have already physically allocated some of that peak. That is conservative but can needlessly block useful parallel work. The new gate computes for each measured filesystem device:

```
available_additional = physically_available - configured_floor
                     - external_process_remaining_growth
                     - sum(active_peak_growth - proven_allocated_growth)
```

A worker's growth credit is bounded by its own peak reservation and must be exact claim-token/device/sample bound. Unknown realized growth gets **zero credit**; unbounded or incomplete external process inventory holds. Allocation is physical additional filesystem occupancy (not nominal input/output size, sparse size, encoding bytes processed, or shared/reflinked bytes). Only already-existing, durable, exclusive allocated bytes that remain accounted in the later free-space observation qualify. If temp truncation/deletion or cleanup is possible during observation, do not credit it. Admission includes all expected future merge/mux/temp/browser staging copies and a conservative floor, not just final master size. CPU/RAM/cgroup guards from the existing scheduler remain mandatory and independent.

`capture_measurement()` obtains OS `st_dev` + `statvfs` available blocks, normalizes aliases to one device with conservative minimum free, rechecks device identity, and rejects any unknown device, missing configured device, incomplete process inventory or >1s measurement window. The sample uses the earliest monotonic timestamp and is rejected if not same host/boot epoch or >5s old when transaction admission happens. Floors are fixed by configuration, not adjustable through a measurement. A device below floor triggers safe pause even if the candidate writes elsewhere. Actual growth and external process inventory adapters must be supplied and reviewed; the sampler alone cannot establish them. Different filesystems never lend each other capacity.

Synthetic measured example in regression: active reservation 6GiB, proven allocated 4GiB, current free16GiB, floor8GiB. Prior conservative formula: 16−8−6 =2GiB additional. Remaining-growth formula: 16−8−(6−4)=6GiB additional. A new 5GiB job fits only with the valid exact credit. This quantifies *admission headroom*, not render throughput or present system capacity.

### 2. Atomic exact-edition/checkpoint claims

SQLite `BEGIN IMMEDIATE` protects the claim transaction (not the render loop). Canonical identity binds native source and program hashes, visual/layout hashes, native audio mode, format and exact intended/encoded duration. The canonical logical output identity (hash, not private path) is unique independently of edition. Complete same-sample cross-route inventory must exclude any external equivalent edition/destination; keep other routes fenced while committing. An expired claim enters RECONCILE and retains its reservation, not a fresh worker. A paused job resumes only with the same exact spec, output key, total segment plan and latest checkpoint after a fresh exact supervisor termination proof. An unrelated checkpoint may not be adopted for a new job. Busy returns a hold, not a competing request.

Each contiguous independently verified segment is committed with SHA, verification receipt, previous checkpoint and newly derived checkpoint hash. Exact retry of an already committed segment is idempotent; conflicting receipt, gap or stale checkpoint rejects. A worker heartbeat requires another fresh capacity sample and cannot extend a claim when resource floor is insufficient. Checkpoint writes alone do not extend leases. Full output requires all segments and exact terminal verification/worker-stop receipt, persists output and full-verification SHA, and enters OUTPUT_PRODUCED only — never publication-ready. Exact duplicate final byte hash cannot be accepted into another edition. Local media authenticity, actual renderer process/fencing, fsync/atomically renamed files and independent QA remain separate designated adapters.

## Integration shape

- Run shadow comparison first on private real observations. Create these tables only during an explicitly reviewed migration, outside an existing DB transaction. Use the **same local SQLite ledger and atomic admission transaction ownership** as current scheduler; adapt or replace its claim/reservation operation rather than run two competing admission databases. Cross-route lease/inventory must be held by current scheduler/release coordinator. Existing live jobs must first be imported/reconciled with exact identities, actual allocated-growth proof and external resource reservations. Do not steal an expired worker or change current floors. This module is not itself a process supervisor, file verifier, transfer provider, or publish adapter.
- Observe real free space and external process growth, including separate output/staging devices. Sample only safe durable growth already included in observed occupancy. Retain full reservation if observation incomplete; never extrapolate from elapsed time. Maintain existing CPU/RAM limits, heartbeat, existing history, preserved source archives and cleanup protection. Continue to prefer materially distinct, independently QA-approved native editions; this prevents exact duplicate computation, not repetitive-content policy violations.
- Before launching a claimed worker, recheck process fencing and actual source/full checkpoint bytes. Workers write to token-scoped temporary output then verify and promote only the fenced exact segment under the current owner transaction. `pause_confirmed` requires current supervisor proof of stopped process and exact latest checkpoint; don't infer it from TTL. On interrupted output completion, reconcile exact full-byte verification before releasing reservation. Do not use fabricated proof hashes.
- Separate tests are synthetic metadata only, using Python 3.12.16 and real SQLite 3.55.0 in-memory, including named shared in-memory database and 24 simultaneous separate-connection claim contenders. This proves the database's isolated transaction/uniqueness control flow, not file-backed WAL behavior on production storage. Run `python -m unittest -v test_exact_capacity_gate.py` from this directory. The same tests were executed with source loaded from stdin on a read-only attached computer (no files or actual renderer changed).

## Remaining validation before production

Integrate under real existing scheduler transaction and current process/QA adapters; prove same-host/boot snapshot freshness, cgroup CPU/RAM budgets, stable physical allocation observations (including sparse/reflink/dedup exclusions), exact segment-file rename+fsync and checkpoint recovery under crash, local file-backed WAL contention, and end-to-end on a small authorized mock job while real publishing remains untouched. Measure actual completed content/video minutes per wall minute, p95 memory/disk peaks, frames per second and cache reuse before claiming speed gains. Compare identical native source and visual setting with prior scheduler; do not trade quality for a throughput metric.

Primary documentation: [SQLite transactions](https://www.sqlite.org/lang_transaction.html), [SQLite WAL](https://www.sqlite.org/wal.html), [Python os.statvfs](https://docs.python.org/3/library/os.html#os.statvfs).
