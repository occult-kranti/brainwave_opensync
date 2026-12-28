# Persistent-only rendering guard (source-only)

This adapter targets the #033 440 Hz Ascend production runner and does not change audio, visual timing, source files, or encode settings. It verifies the corresponding pinned source-delta checksums and requires the separately retained original engine/source pack and companion `portal33.py` / `guard33.py`. Private media and delivery references are not part of this source handoff.

Run `python -B disk33.py test` only in the verified companion directory. The 19 original checks and 24 additional rejection checks passed in the source review. No actual main-workspace render from this adapter is yet certified.

A bounded `probe` requires independently verified assigned RAM when no finite cgroup memory limit is observable. Do not substitute host MemTotal, MemAvailable, or an estimate for the assigned ceiling. Persistent-storage reserve, process-tree RSS cap, CPU availability and idle-worker checks, OOM telemetry, and real 4 KiB file-limit enforcement must all pass. No shared-memory writes are needed for this specific persistent-only runner. If any evidence is unavailable or a guard fails, keep the job on HOLD. No render, upload, authentication, quota workaround, or external spend is performed by the test/probe.
