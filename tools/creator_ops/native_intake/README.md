# OpenSync Creator Ops · native video intake and uploader

A local Python tool for matching native OpenSync render receipts with the exact master and cover, staging a private draft, verifying both tracks, and preparing a reviewed resumable upload. The normal entry point runs offline. The official adapter stays separate and disabled by default.

## Start offline

Use Python 3.11 or newer on a POSIX system with SQLite JSON support. The strict media check needs FFmpeg and FFprobe on PATH. The included tests and cover tools use Pillow. The offline workflow does not require a Google account, keyring, API project, vidIQ or any paid services.

Run from the unpacked project directory.

```sh
python -m unittest discover -s tests -q
python benchmark_offline.py
python -m opensync --help
python -m opensync inspect QA.json master.mp4 cover.jpg
```

The last command expects three real files. It reads the local receipt, hashes the video and the cover, checks the known source and motion evidence, and prints the canonical edition and its recorded aliases. It does not run the decoder or modify any files. Keep the original QA JSON. Use the reviewed render workflow for unrecognized receipts.

## Stage a draft locally

Use a fresh private directory. Keep this database separate from existing publisher databases. Store only trusted render outputs and metadata on the same private local machine.

```sh
umask 077
mkdir -m 700 private-state
python -m opensync stage --db private-state/queue.sqlite metadata.json QA.json master.mp4 cover.jpg
python -m opensync list --db private-state/queue.sqlite
```

Create metadata.json with these exact fields. This example is illustrative. The placeholder channel is intentionally invalid. Choose the channel and all settings from the owner's review. Use the actual encoded duration, not the intended displayed label.

```json
{
  "channel": "REPLACE_WITH_EXACT_CHANNEL_ID",
  "title": "288 Hz Pure Tone | Ascend Portal 1:11:11",
  "description": "288 Hz in both channels.",
  "tags": ["frequency", "meditation"],
  "category": "22",
  "kids": false,
  "notify": false,
  "publish_at": null,
  "family": "Ascend",
  "mode": "equal-channel",
  "frequency": "288 Hz",
  "duration": 4270,
  "kind": "long"
}
```

- Choose Ascend, Astral Vision, Dense Sand or Mandelbrot only when the receipt agrees. A historical Ascend Portal digest and its canonical Ascend digest refer to the same edition.
- Each channel can stage one job per source, family, kind and duration. A second export is held for reconciliation even when its file bytes or recipe change. Local slot matching does not establish a complete channel inventory.
- The native project uses 70 or 141 encoded seconds for Shorts, and 4270, 8541, 12812, 17083 or 21354 seconds for the five long durations. A 70-second file has the creator's intended 1:11 label. Only the platform can confirm actual displayed time.
- The current intake supports stationary equal-channel and binaural labels. For a two-stage equal-channel Short with distinct tones, label the frequency as the opening value. The title must begin with the measured opening frequency followed by Opening Tone. The first description line must show both measured frequencies in order, for example “237 Hz → 183.5 Hz · equal channels”. The original caption and decoded windows must support this change across the whole duration. Other changing programs need separate review. No source audio, motion, captions or audience flags are changed by ingest.

## Verify and review

Use the exact key printed by stage for JOB. Local verify reads the media before and after a full, single-decoder-thread FFmpeg pass to a null sink. It can take substantial time on long videos. Set --decode-timeout in seconds if required, up to 43200. A completed technical check leaves the staged job in DRAFT.

```sh
python -m opensync verify --db private-state/queue.sqlite JOB
python -m opensync show --db private-state/queue.sqlite JOB
python -m opensync review-fields --db private-state/queue.sqlite JOB > private-state/review.json
python -m opensync.live_ops --db private-state/queue.sqlite --job JOB --dry-run upload
```

The local review form starts with three false fields. Confirm rights, actual visual review of the exact cover and an independent distinct-edition inventory check separately. Check source authorship, actual-frame attribution, any ad claim and all relevant YouTube disclosures. Leave the job in DRAFT if any review is incomplete. SHA-256 verifies equality with trusted records. It cannot authenticate who authored the original QA or attest to licensing.

Only a matching completed review can promote the local native draft. The separate queue approval requires the exact identity displayed by show. Neither action contacts YouTube.

```sh
python -m opensync review --db private-state/queue.sqlite JOB private-state/review.json
python -m opensync.core approve --db private-state/queue.sqlite JOB EXACT_IDENTITY
```

Do not use generic core drafts for native releases. The official CLI checks native binding, a stored strict decode, matching review and job approval before it opens an OS keyring. A local approval is never sufficient to publish.

## Live operation remains separate

There is no setup or deployment in this archive. No login, token, cookie, session URL, production database, private media or private configuration is included. This is an adaptation of the [owner's official adapter](https://github.com/occult-kranti/brainwave_opensync/blob/1e159f3731bcfed25cc829357474a754eb82baa8/tools/creator_ops/LIVE_ADAPTER.md). See UPSTREAM.json for the precise sources. The [Google resumable protocol](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol) and [official example](https://github.com/youtube/api-samples/blob/master/python/upload_video.py) informed the implementation. No third-party publishing backend is included.

The official adapter accepts only explicit, current owner authorization for a single exact job and channel, a previously authorized Google project, an existing supported OS keyring and an independent complete upload inventory. A declined session stays stopped. There is no automatic sign-in or fallback route. Do not put tokens in the source, database, command line or review forms.

The upstream instructions describe the protocol and keyring boundary. This package tightens the live CLI. It requires just the operations for that invocation. Upload requires read and upload, cover requires read and cover, schedule requires read and schedule, and inspection or reconciliation requires read. A fresh inventory must reconcile every owner upload to a verified artifact and edition. An unknown or ambiguous entry holds the job. Inventory retrieval alone cannot recover the source hashes. Keep local quota limits below the current independently verified allowance. The adapter cannot measure remaining live quota in advance.

One transaction sends at most one 4 MiB chunk by default. Up to eight sequential chunks can be requested per invocation using --chunks with an explicit matching or higher max_chunks limit (maximum 8) in the owner approval. Each response must confirm the expected byte range. A timeout triggers a same-session status check before continuing. An uncertain initial request is held for reconciliation. Never create a new job or retry a fresh insert to resolve an ambiguous one. The uploader initially requests private status. It checks the channel, exact media and reviewed notification preference. Remote acceptance is distinct from processing, cover confirmation, scheduling and verified public visibility.

No automatic worker, public posting, dispatch schedule or credentials were enabled. Test the production integration independently under a renewed owner authorization before use. This package is a local engineering handoff, with no security certification or live service validation.
