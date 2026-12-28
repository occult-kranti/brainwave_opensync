# Sequential verified archive provider (source-only)

Offline prototype; no live requests, credentials, real source identifiers, media or actual restore included. Intended to be integrated by a separate reviewed adapter into an explicitly pinned, guarded replay. Do not modify or weaken the original worker guard.

`python -B -m unittest -v test_streaming_provider.py` uses only synthetic bytes, in-memory ZIPs, and injected callbacks. Expected 7 passing tests. No writes/network.

Caller responsibilities:
- Acquire authorized private source references and expected archive/member/aggregate SHA256 and sizes from an independently authenticated manifest. Pass only non-secret descriptors to the provider. Implement a bounded binary opener; do not log session URLs/tokens or retry without explicit authorized policy.
- Provider accepts one archive at a time, fully verifies exact size, archive SHA256, unique ZIP_STORED member, CRC at full read, member size and SHA256 before yielding. It checks source order and aggregate logical size and SHA256 after all members exhaust. Do not promote partial media until full input, audio/video payload, MP4 size/SHA, guarded physical readback, and exclusive no-overwrite rename all succeed.
- Retain the original CPU, RAM, tmpfs, file-size and lock guard. Additionally call require_space(actual_free_bytes, output_remaining, disk_stage) before starting and within the supplied gate. Root floor 15,470,000,000 bytes plus 32,000,000 margin. This function has no authority to reduce protections. If insufficient, hold safely.
- Per-archive input at most 50,332,234 bytes; ZIP member at most 50,331,648 bytes. Archive is consumed in RAM and closed before member yield, no local archive writes. Allow memory headroom for archive+member, caller previous slice and buffering; original guard conducts actual live admission. This is a staging bound, not a measured production RAM estimate. Use one worker, no prefetch. Good fit only with proven available storage; current workspace may be below required capacity.
- The replay code currently expects all local audio archive paths. Add an explicit reviewed provider injection and re-pin/test the replay. Never monkeypatch the pinned module silently. No live download, restore, upload, deletion, or guard change was attempted in this package.
