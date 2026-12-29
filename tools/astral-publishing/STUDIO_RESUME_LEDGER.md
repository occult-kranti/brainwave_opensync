# Studio resume ledger (offline source-only)

The actual pipeline bottleneck is an interrupted browser transfer, not rendering of a fully validated physical master. The normal Studio resume control preserves an existing draft; never start a duplicate because an executor/browser disconnected. Official [YouTube upload troubleshooting](https://support.google.com/youtube/answer/4525858) allows a same-file continuation within 24 hours. The ledger conservatively measures that window from original intent, not from repeated reconnects. It does not recreate a missing/expired session.

## Contract
- A durable, per-channel shared snapshot must have an atomic cross-process compare-and-swap implementation. Persist `INITIATING` before the external create action. Only a successful `transact` result containing a fresh action constitutes a one-time action ticket. A second start for an existing key, semantic edition or exact hash is refused. Never execute a previously returned ticket after a crash; reconcile original inventory instead.
- Policy pins real per-workspace disk/RAM floors and global active-lane cap. Fresh observations (30 seconds) and exact local size/SHA, authority and complete owner inventory are supplied by trusted adapters; resource estimates include remaining materialization and transient buffers. An ambiguous browser failure preserves its workspace lease until verified local transfer stop. No lease expires into a new upload. An already assigned draft stays associated even if it disappears.
- The adapter must independently verify channel identity, title, exact matching draft and operation association; matching filename/title/percentage alone is insufficient. On lost initialization, only a unique exact owner inventory match plus independently proven original-operations association can bind a draft. If no proof, HOLD for manual reconciliation. Never choose another candidate automatically or infer exact remote SHA from Studio.
- `claimResume` needs a fresh observation of the same private draft with the normal resume control and matched local file, within the original 24-hour window, under guards and authorization. After action, observe the SAME ID. Percent is an observed UI value, not acknowledged bytes. Scheduling/public state requires independent actual observation and completed transfer/checks; SD is distinct from HD.
- The ledger never initiates network or browser actions, publishes, changes metadata, uses credentials, or bypasses provider limits. No platform or approval inputs are fabricated. Actual scheduler imports this module only after integrating real CAS/approval/guard/evidence adapters and a dry-run; no current worker is replaced automatically. A channel-wide quota/policy stop applies across routes.

Example wiring (pseudocode, not a live uploader):
```js
const {transact,dashboard} = require("./studio_resume_ledger");
const receipt = transact(sharedCAS, trustedEvent);
// Only after durable CAS:
if (receipt.action) ordinarySupportedStudioAdapter.dispatchOnce(receipt.action);
return dashboard(receipt.state);
```
A dispatch exception produces an `interrupt` event, not a new claim. Never retry the external create on unknown response. A subsequent Studio read writes `observe`; explicit local-stop evidence releases the workspace if required. The dashboard consumes sanitized observed state and last observation time; no draft ID/session secret is returned there.

## Official API path is different
The companion `resumable_transport_guard.js` is offline-only; requires owner-authorized normal OAuth/API. [Official YouTube resumable protocol](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol) specifies an empty status PUT, actual 308 Range and fixed chunk size apart from final. `apiRange` rejects impossible prefixes and regression; `apiChunk` rejects changing the caller's pinned chunk size. The real durable API job must pin chunk size before the first POST, hold on expired or ambiguous initialization, and use the existing exact certificate reader. Do not convert Studio percentages to API cursor, claim direct Drive-to-YouTube upload, or attempt to retrieve a browser bearer token. [Video status documentation](https://developers.google.com/youtube/data/reference/rest/v3/videos); [channel upload limit](https://support.google.com/youtube/answer/10383400).

## Tests
Run `node test_studio_resume_ledger.js` from this directory. Synthetic deterministic tests cover write-ahead CAS and lost initialization, duplicate edition/hash rejection, resource guards, uncertain lease, explicit stop, same ID 48→50 resume, 24h expiry, stale observations, private vs scheduled vs public SD/HD, exact API 308 prefix and pinned chunk/final byte size. Test execution via isolated V8 with injected CommonJS loader; no real persistent store, browser or API tested. See the actual test file. 
