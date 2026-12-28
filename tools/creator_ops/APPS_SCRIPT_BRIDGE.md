# Optional owner-managed Apps Script bridge (private-only, offline-tested)

This bridge is a source-only fallback for the existing uploader when the owner prefers Apps Script-managed OAuth over desktop OAuth. It is **not deployed, not authenticated, not a public-release tool**. The direct Creator Ops adapter remains preferred for long uploads and full mutation journals.

## Why this route
The existing saved Apps Script uploader was inspected read-only: it has a fixed 60-entry manifest, UserProperties session ledger and official resumable API calls. Its existing release functions, triggers and entries are not modified by this bridge. The old initializer was public-first and saved the resumable session only after POST; the new independent, namespaced bridge is private-first and writes a dispatch intent before POST. Never run the old release functions for a new job.

Apps Script issues an authorization token to the owner-run script itself, using the project's configured scopes. No desktop client JSON or token export is needed. This does not avoid YouTube feature, policy, channel, API or Apps Script quotas. The owner must consent in Google's own interface. No standalone web app, network-facing token proxy, or automatic trigger is included.

## First action only — verify identity without a job

In the existing publishing account open [Apps Script](https://script.google.com/home) and identify the exact owner-only project. Check ownership, editors, source (including top-level initializers), triggers, enabled services and existing scopes before saving or running anything. A shared .gs text file is not a project. Never run the old initializer or queue. Stop if the project cannot be verified.

If the reviewed project already has the YouTube v3 advanced service and youtube.readonly, add only [owner_probe.gs](owner_probe.gs) as a separate file. Select **ocCheckOwnerChannel** explicitly and run once. It uses [channels.list with mine=true](https://developers.google.com/youtube/v3/docs/channels/list) and asks for no Drive, upload or token access. Google consent is project-wide. Decline unexpected grants. Only accept the single result `READ_ONLY_CHANNEL_MATCH UCm0mv4hgDkccJnxmzWqUQPw`. This proves the channel match only.

If legacy code or grants prevent isolation, the owner can instead run this check in a blank private standalone Apps Script project with [the probe-only manifest](owner_probe.manifest.json) as appsscript.json and just the probe file. Never replace a legacy manifest. No deployment or trigger. Adding the [advanced service](https://developers.google.com/apps-script/guides/services/advanced) enables the API automatically on an Apps Script default project. A standard project needs the API enabled already. Stop on policy, access or quota refusal. Consent and quota belong to the selected project. Never rotate projects to bypass restrictions.

## Later queue handoff — only after exclusive release ownership

Use the reviewed owner project with YouTube v3 and Drive v3 enabled and the four explicit scopes below. [Granular consent](https://developers.google.com/apps-script/concepts/scopes) is checked before inspection and transfer. Keep the bridge disabled during other publishing. The probe manifest alone cannot authorize transfer.

For an approved local Creator Ops job use the Python API below instead of hand-editing the job in step 4. It supports private-only category 22, notifications off, with exact provenance tags already approved. Verify source, QA envelope, quota, absence of a pending direct session and exclusive control across Studio, vidIQ, direct and legacy routes before attesting. The queue cannot observe those external routes. Use the actual UTC epoch in milliseconds of reconciliation (within five minutes).

```python
from bridge_queue import reserve, accept
from creator_ops import canonical

config = reserve(q, job_key, identity=approved_identity,
                 drive=private_ids,  # folder, video, cover, qa
                 envelope=reviewed_envelope_path.read_bytes(),
                 reconciled_ms=inventory_time_ms, exclusive_clear=owner_confirmed)
# Privately retain canonical(config) and use that exact JSON as OC_CONFIG.
# After step 8 and independent owner verification of the exact private video only:
accept(q, job_key, readback_dict, owner_verified=owner_verified)
```

Reservation places the row in RECONCILE with its config digest before returning. Direct transfers on that channel remain blocked until matching private readback. Preserve the exact config offline. A lost config, stale reservation, failed upload or ambiguous receipt requires manual reconciliation. Never reset or recreate the row. The editor readback is an owner attestation, not a signed API response. Acceptance records ACCEPTED_PRIVATE only. No public release, processing confirmation or automatic scheduler is included.

## Owner setup
1. Open the existing owner-only Apps Script project at [Apps Script](https://script.google.com/home), not a public copy. Ensure project editors and the queue artifact folder are owner-only. Do not modify or start old scheduled releases; confirm old uploader and every other route (Studio/direct adapter/vidIQ) are not uploading this exact edition. If this cannot be proven, stop. Existing project OAuth may still prompt for additional permissions.
2. Add a separate script file with the contents of `apps_script_bridge.gs`. Keep its `oc*` names independent; do not replace legacy code or manifest. Inspect the existing manifest scopes, preserving required old scopes; the new bridge needs `https://www.googleapis.com/auth/script.external_request`, `https://www.googleapis.com/auth/drive.readonly`, `https://www.googleapis.com/auth/youtube.readonly`, and `https://www.googleapis.com/auth/youtube.upload`. Do not add broad write scopes for the bridge. Existing project service/API authorization and Google-managed project eligibility must be verified in the editor; no new paid service or separate Cloud project is needed for this approach.
3. Prepare one exact native-media job. Upload to a private My Drive folder (no link or external/domain/editor sharing). The MP4, JPEG cover (<=2MiB), and QA envelope must each have native file SHA-256, size, version, owner-only direct permissions and download capability. The QA envelope is a small JSON file created only after successful local native-source, render/cover quality and full-decode QA, linking source, edition, approved bytes and renderer receipt. Do not use a synthetic pass or rewrite a failed QA receipt. Example with placeholders:
```json
{"schema":"opensync-bridge-qa-v1","pass":true,"videoSha256":"EXACT_SHA256","coverSha256":"EXACT_SHA256","sourceSha256":"EXACT_SHA256","editionHash":"EXACT_SHA256","rendererReceiptSha256":"EXACT_SHA256","kind":"SHORT"}
```
The pass assertion remains an owner/reviewer attestation; Drive checksum proves envelope bytes, not whether underlying review was truthful. Preserve source renderer receipt securely.
4. In the private script editor replace `OC_CONFIG = null` with a literal JSON object containing exact approved metadata and receipts. Example (placeholder strings are deliberately rejected):
```json
{"channel":"UC_EXACT_CHANNEL_ID","folder":"PRIVATE_DRIVE_FOLDER_ID","editionHash":"RECIPE_SHA256","sourceHash":"NATIVE_AUDIO_SHA256","reconciled":true,"reconciledAt":0,"rightsApproved":true,"qaApproved":true,"video":{"id":"MP4_FILE_ID","sha256":"VIDEO_SHA256","size":0},"cover":{"id":"JPEG_FILE_ID","sha256":"COVER_SHA256","size":0},"qa":{"id":"QA_JSON_FILE_ID","sha256":"QA_SHA256","size":0},"metadata":{"title":"EXACT APPROVED TITLE","description":"EXACT APPROVED DESCRIPTION","tags":["oc-a-VIDEO_SHA256","oc-e-RECIPE_SHA256"],"madeForKids":false},"kind":"SHORT","destination":"PRIVATE_ONLY"}
```
Use actual millisecond UTC epoch for the current completed manually reconciled inventory snapshot. Exact provenance tags are explicit approved tags, not descriptions/hashtags. Also retain any owner-approved relevant normal tags inside local 500-character gate. Do not invent tags or change already published metadata to retrofit markers.
5. Run **ocAuthorizeAndInspect** from the owner editor. Google may present consent. Confirm exact expected channel. It makes only GET calls: owner channel, folder/file receipts, bounded complete uploads inventory and exact matching tags/title. If an older route has no markers, title comparison alone is insufficient: independently reconcile the dashboard/source recipe, Studio processing/private/scheduled entries and all other queues. Any match, incomplete inventory, wrong account, unknown privacy, or failed permission/source proof holds the job. The read-only result prints exact channel, inventory count and approval phrase; no secrets are printed.
6. Owner reviews actual metadata, audience, source rights, exact video and cover, current Studio/queue inventory, and intended **private** destination. Copy returned phrase into `OC_APPROVAL` and run **ocApproveExactJob**. It repeats inspection, persists exact digest and immutable source versions in owner UserProperties, refuses another unresolved bridge job. It does not upload.
7. Owner manually runs **ocRunPrivateUpload** until `ACCEPTED_PRIVATE_UNVERIFIED_PROCESSING`, retry later, or hold. Each invocation checks source versions + ownership, probes the remote cursor, sends at most three 8MiB aligned chunks and aims to start no new chunk after 70 seconds. Apps Script does not expose a per-request network timeout and platform execution limit may intervene; durable state prevents unsafe fresh initiation. A local 10-insert/Pacific-day cap is conservative, not a claim of actual remaining provider quota. 403/429, expired session, invalid range, ambiguous initiation, early final response or retry exhaustion requires owner reconciliation. Do not reset/delete held state or recreate sessions blindly.
8. Run **ocReadback** to retrieve exact remote identity, privacy, upload/processing status and approved metadata comparison. An accepted private video is not public, published or processing-complete. Finish cover selection/verification and scheduling through official Studio or the reviewed direct adapter with separate exact approval; no automatic cover mutation, Premiere, public scheduling or publish here. Do not start another route for the same accepted edition.

## Limitations
- UserProperties holds the resumable session server-side, associated with exact job digest; script project access must remain private. Keep session/property exports, configuration, real IDs and media out of Git and logs. On final accepted receipt the session URL is removed. Ambiguous/held sessions are preserved privately for manual reconciliation and are never reused across jobs. No network or API token logs.
- A 30MB Short can fit in a few invocations. Large long-form products require many owner-driven resumptions and verification of actual Apps Script runtime/quota; the desktop adapter or existing Studio route is preferable. No compression changes or render workaround is claimed. Server transport is not permission bypass. No live cloud/browser deployment was possible for this checkpoint.
- Exact cross-route identity depends on local inventory and approved provenance; YouTube API tags/title are not a byte digest of historical unmarked videos. Incomplete or uncertain evidence blocks. Project-level quota and channel-level posting limitations apply across routes.
- Tests in `test_apps_script_bridge.js` execute the real bridge source in isolated JS with fake Apps Script service objects, deterministic fake digest and mock HTTP only. SHA-256 implementation itself is delegated to Apps Script Utilities. Node command: `node tools/creator_ops/test_apps_script_bridge.js`. Run from the repository root under Node with the repository ES module settings. Python queue tests run via `python -m unittest discover -s tools/creator_ops`.

## Primary documentation
- [Apps Script OAuth token](https://developers.google.com/apps-script/reference/script/script-app#getOAuthToken())
- [YouTube Apps Script quickstart](https://developers.google.com/youtube/data/quickstart/apps-script)
- [YouTube resumable upload protocol](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol)
- [Drive files fields, including SHA-256](https://developers.google.com/workspace/drive/api/reference/rest/v3/files)
- [Apps Script quotas](https://developers.google.com/apps-script/guides/services/quotas)
- [YouTube video insert](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert)
- [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies)

### Unconfigured installation check

With OC_CONFIG null and OC_APPROVAL empty run only `ocBridgeReadOnlyCheck`. It checks required scopes, exact channel and empty-job rejection, then reads Drive folder and JSON metadata. Only aggregate owner-private name matches are logged. Filename counts are discovery hints, never proof of approval or a complete job. No file content, session, upload, approval, scheduling or trigger is accessed by this check. For an actual reserved and independently approved config the GET-only entry point is `ocAuthorizeAndInspect`.
