# Offline cross-component publishing shadow

No live requests, credentials, giant rendering, media alteration, uploads, account changes or DB migration. The actual publisher remains the exclusive owner of active transfers. This harness is an acceptance test and a read-only snapshot decision view, not a replacement publisher.

## Run

```bash
python -m unittest -v
node pinned/resumable_transport_guard.test.js
python shadow.py --snapshot /authorized/local/snapshot.json \
  --receipt-dir /authorized/local/cutdown_planner \
  --portrait-dir /authorized/local/portrait_reuse_receipts
```

Runtime: Python 3.12, NumPy/Pillow for pinned portrait module imports, Node 24. No network or FFmpeg media work in the shadow tests. Use `--now <UTC epoch>` solely to replay a historical snapshot's decision; omit for a fresh live-time age check. Keep actual input snapshots and outputs private. Snapshot shape is documented by the synthetic fixture in test_shadow.py. Do not commit actual platform IDs, media hashes, local-only paths, secrets or receipt inputs.

## Integration

All five pinned modules are content-hash checked before import. Exact upstream commit and path in pins.json; small immutable code copies make the acceptance suite reproducible without fetching dependencies at runtime. Updating upstream requires explicit re-pin and regression run.

1. Read the authorized dashboard snapshot without changing the actual publisher or copying a live database. The 180-stock aggregate and matrix public counts are not a complete channel deduplication inventory. An active external private/pending transfer owns the upload lane, even if it is not represented by a new scheduler job. A canceled old ID is retained as a tombstone, never a live transfer. Stale snapshots retain observed facts and request fresh evidence; no elapsed-time promotion.
2. Read compact proof receipts with the pinned auditor, binding complete native frame/sample counts and input SHA. Report each respective blocker. One existing long direct QA worker owns the verification lane; do not start a duplicate. Offline A/V proof does not establish an approved actual cover or transferable master. Disk need includes explicit reserve and possible browser second staging copy.
3. Run the pinned portrait route on canary metadata only. It is not possible to authorize a genuinely new clip merely from a visual crop that looks promising: require complete distinct inventory, actual geometry/native-equivalence review, source/window binding, and a materially faster same-hardware comparison. Even then it is a candidate requiring full QA.
4. Synthetic acceptance builds a short byte fixture—not media—from fixed data, uses injected offline transport, and binds job/source/certificate identity to the scheduler's fenced lease. Interrupted partial PUT resumes from the server-confirmed unaligned cursor with exactly one synthetic insert. Ambiguous initiation or missing/dedup inventory enters reconciliation without another insert. Private acceptance and API processed/public are separate; explicit synthetic HD, notice and cover observation is also required by the state machine. Both bridge functions reject real channel/input bytes and only admit the known fixture.

## Actual observation replay (private snapshot, not distributed)

At the observed dashboard checkpoint, 22 previously ready ordinary releases were publicly verified; ordinary READY backlog was zero; one fresh 11h private upload was active at the observed 26%, old attempt canceled by explicit owner approval. The snapshot was not a channel-wide inventory. The shadow decision was observe-only, no restarting/duplicate. 10h offline A/V proof completed but actual cover, transfer route and staging reserve were not established; 9h stream/audio verified and a separate video QA worker active. Others remained held behind that worker. Two actual portrait canaries remained HOLD_INVENTORY. All of these are point-in-time observations, not live state guarantees or directives.

## Remaining bridge

- Establish real read-only dashboard/inventory and process supervisor adapters producing fresh exact-ID receipts. Do not infer title matches, timestamps or remote presence constitute identity.
- Build official OAuth-bound transport and durable secret/session store separately; use exact server byte acknowledgments, budget and approval gates. No credentials in ordinary state. Respect platform limits. Existing Studio transfer is not an API resumable session.
- Reconcile initial live publisher holds and external workers before any production stage lease. Bind real source/cover verifiers and QA receipts. The current synthetic bridge intentionally cannot perform live network calls or accept actual channel bytes.
- Present read-only confidence/hold results; no auto-merge/deploy/import. Only after a separately authorized and observed transport path exists can a real orchestrator take ownership. Do not manipulate existing active transfers to demonstrate the new harness.

## Long-cover heading reservations

New long editions only: four independent families (Dense Sand, Ascend, Astral Vision, Mandelbrot). The first ten planned slots of each family use Chakra Tuning Meditation; subsequent slots use the actual preset name. Plan coordinator reserves exact scheduler job identity with explicit contiguous per-family ordinal **before** any workers start; never allocate from finish order. Do not reassign slots if a worker fails. Identical edition retries/re-renders use the same immutable job identity and slot; a distinct edition requires a new explicit planned ordinal. Shorts, previews and historical cover retouches are excluded permanently. No live migration; production should replay the approved exact-edition plan before enabling workers. Counts show planned reservations separately from scheduler-confirmed Public. Scheduled or accepted is not Public.

Headers combine frequency + target duration. No Ads Added badge requires fresh job-bound verified creator settings, not assumed absence of platform ads. A fresh saved cover receipt binds exact job, remote ID and cover SHA. Public propagation lag returns SAVED_WAIT_PROPAGATION_DO_NOT_RESEND, not an instruction to upload the thumbnail again. Different/unknown saved state requires verification before any write. No actual platform access or retouch is performed by this module.
