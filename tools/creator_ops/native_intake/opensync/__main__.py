"""Offline OpenSync intake. No network calls, account access or publishing."""
import argparse
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from .core import Queue
from .evidence import inspect_media
from .intake import read_json, review, review_fields, verify


def summary(queue, key):
    job, binding = queue.row(key), queue.binding(key)
    result = {k: job[k] for k in ("key", "identity", "state", "confirmed", "reason")}
    result["native_bound"] = bool(binding)
    result["approved"] = job["identity"] == job["approval"]
    if binding:
        result["proof"] = binding["proof"]
        if binding["technical"]:
            result["decode"] = binding["technical"]["ffprobe_streams"]
    return result


def run(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (
        ("inspect", "Check the original QA receipt against actual video and cover bytes"),
        ("stage", "Create or recover the same local draft using a receipt and metadata"),
        ("verify", "Fully decode a staged file to a null sink and save technical evidence"),
        ("review-fields", "Display the identifiers and unchecked review fields for an owner"),
        ("review", "Check the exact owner review and mark the job locally READY"),
        ("show", "Show the current local state"),
        ("list", "List local jobs only"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        if name != "inspect":
            cmd.add_argument("--db", required=True, type=Path)
        if name == "stage":
            cmd.add_argument("metadata", type=Path)
        if name in ("stage", "inspect"):
            for field in ("receipt", "video", "cover"):
                cmd.add_argument(field, type=Path)
        elif name != "list":
            cmd.add_argument("job")
        if name == "verify":
            cmd.add_argument("--decode-timeout", type=int, default=3600)
        if name == "review":
            cmd.add_argument("owner_review", type=Path)
    a = parser.parse_args(args)
    if a.action == "inspect":
        return inspect_media(a.receipt, a.video, a.cover)
    if a.action != "stage" and not a.db.is_file():
        raise ValueError("existing private queue required")
    with closing(Queue(a.db)) as q:
        if a.action == "list":
            return [dict(r) for r in q.c.execute(
                "SELECT key,state,confirmed,reason FROM jobs ORDER BY rowid")]
        if a.action == "stage":
            key = q.draft(read_json(a.metadata), a.video, a.cover, receipt=a.receipt)
            return summary(q, key)
        if a.action == "verify":
            verify(q, a.job, a.decode_timeout)
        elif a.action == "review-fields":
            return review_fields(q, a.job)
        elif a.action == "review":
            review(q, a.job, read_json(a.owner_review))
        return summary(q, a.job)


def main():
    try:
        print(json.dumps(run(), indent=2, ensure_ascii=False, allow_nan=False))
    except (OSError, TypeError, ValueError, KeyError, sqlite3.Error,
            subprocess.SubprocessError, RecursionError) as exc:
        # Local validation errors contain useful gate names. Never log CLI paths,
        # raw subprocess output, account records or credentials.
        message = str(exc) if type(exc) is ValueError and len(str(exc)) < 128 else type(exc).__name__
        print(json.dumps({"state": "HELD", "reason": message}), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
