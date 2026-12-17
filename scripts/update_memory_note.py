#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from note_utils import STATUS_VALUES, now_iso, replace_frontmatter_value
from redaction import SensitiveContentError, require_safe_or_confirmed


SECTION_TITLES = {
    "snapshot": "Snapshot",
    "objective": "Objective",
    "constraints": "Constraints",
    "effective-steps": "Effective Steps",
    "reproduction-steps": "Reproduction Steps",
    "decisions": "Decisions",
    "commands-and-artifacts": "Commands And Artifacts",
    "validation": "Validation",
    "risks-and-open-questions": "Risks And Open Questions",
    "reuse-notes": "Reuse Notes",
    "key-takeaways": "Key Takeaways",
    "trace": "Trace",
}


class FileLock:
    def __init__(
        self,
        target: Path,
        timeout_seconds: float = 10.0,
        poll_seconds: float = 0.1,
        stale_after_seconds: float = 60.0,
    ):
        self.lock_path = target.with_suffix(target.suffix + ".lock")
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self.stale_after_seconds = stale_after_seconds
        self.fd: int | None = None

    def _is_stale(self) -> bool:
        """True when the lock was left behind by a process that no longer holds it."""
        try:
            age = time.time() - self.lock_path.stat().st_mtime
        except OSError:
            return False
        if age > self.stale_after_seconds:
            return True
        try:
            pid = int(self.lock_path.read_text(encoding="utf-8").strip() or 0)
        except (OSError, ValueError):
            return False
        if pid <= 0:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except OSError:
            return False
        return False

    def __enter__(self) -> "FileLock":
        deadline = time.time() + self.timeout_seconds
        while True:
            try:
                self.fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(self.fd, str(os.getpid()).encode("utf-8"))
                return self
            except FileExistsError:
                # A crashed writer leaves the lock forever; reclaim it rather than
                # making the note permanently un-updatable.
                if self._is_stale():
                    try:
                        self.lock_path.unlink()
                        continue
                    except OSError:
                        pass
                if time.time() >= deadline:
                    raise TimeoutError(
                        f"Timed out waiting for lock: {self.lock_path}. "
                        "If no other update is running, delete the lock file and retry."
                    )
                time.sleep(self.poll_seconds)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.lock_path.exists():
            self.lock_path.unlink()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append durable updates into a conversation memory note.",
    )
    parser.add_argument("--path", required=True, help="Path to the memory note")
    parser.add_argument(
        "--section",
        required=True,
        choices=tuple(SECTION_TITLES.keys()),
        help="Target section slug",
    )
    parser.add_argument(
        "--bullet",
        action="append",
        default=[],
        help="Bullet line to append. Repeat for multiple bullets.",
    )
    parser.add_argument("--text", help="Optional paragraph or block to append")
    parser.add_argument(
        "--status",
        choices=STATUS_VALUES,
        help="Optional status value to write into frontmatter",
    )
    parser.add_argument(
        "--timestamp-prefix",
        action="store_true",
        help="Prefix appended bullets with an ISO timestamp",
    )
    parser.add_argument(
        "--allow-duplicates",
        action="store_true",
        help="Append duplicates instead of skipping existing identical lines",
    )
    parser.add_argument(
        "--allow-redacted-write",
        action="store_true",
        help="Allow saving the redacted form when sensitive content is detected.",
    )
    return parser.parse_args()


def atomic_write(path: Path, content: str) -> None:
    # newline="" disables translation, so an LF note is not rewritten as CRLF on
    # Windows and the file keeps whatever line endings it already had.
    handle = tempfile.NamedTemporaryFile(
        "w", delete=False, encoding="utf-8", newline="", dir=path.parent
    )
    temp_name = handle.name
    try:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        os.replace(temp_name, path)
    except BaseException:
        handle.close()
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise


def update_frontmatter(content: str, timestamp: str, status: str | None) -> str:
    updated = replace_frontmatter_value(content, "updated_at", timestamp)
    if status and re.search(r"^status:\s*.*$", updated, flags=re.MULTILINE):
        updated = replace_frontmatter_value(updated, "status", status)
    return updated


def build_entries(args: argparse.Namespace, timestamp: str) -> list[str]:
    entries: list[str] = []
    prefix = f"[{timestamp}] " if args.timestamp_prefix else ""
    for bullet in args.bullet:
        # Accept an already-dashed bullet so "- Outputs:" does not become "- - Outputs:".
        bare_bullet = re.sub(r"^\s*[-*]\s+", "", bullet)
        safe_bullet = require_safe_or_confirmed(
            bare_bullet,
            allow_redacted_write=args.allow_redacted_write,
            field_name="bullet",
        )
        entries.append(f"- {prefix}{safe_bullet}".rstrip())
    if args.text:
        block = require_safe_or_confirmed(
            args.text.rstrip(),
            allow_redacted_write=args.allow_redacted_write,
            field_name="text",
        )
        if prefix:
            block = prefix + block
        entries.append(block)
    return entries


def upsert_section(content: str, title: str, entries: list[str], allow_duplicates: bool) -> str:
    """Append entries to a section, preserving the section's existing formatting.

    The body is kept verbatim and additions are placed after it, so blank lines,
    nested bullets and fenced blocks survive every update. A blank line is
    re-established before the next heading so sections stay separated.
    """
    pattern = re.compile(
        rf"(?ms)^##\s+{re.escape(title)}\s*\n(.*?)(?=^##\s+|\Z)", re.IGNORECASE
    )
    match = pattern.search(content)
    if match:
        body = match.group(1)
        existing = {line.rstrip() for line in body.splitlines()}
        existing.add(body.strip())
        additions = [
            entry
            for entry in entries
            if allow_duplicates or entry.rstrip() not in existing
        ]
        if not additions:
            return content
        new_body = body.rstrip("\n") + "\n\n" + "\n".join(additions) + "\n\n"
        return content[: match.start(1)] + new_body + content[match.end(1) :]

    append_block = f"## {title}\n" + "\n".join(entries) + "\n"
    return content.rstrip() + "\n\n" + append_block + "\n"


def main() -> int:
    args = parse_args()
    note_path = Path(args.path).expanduser().resolve()
    timestamp = now_iso()
    try:
        entries = build_entries(args, timestamp)
    except SensitiveContentError as exc:
        raise SystemExit(str(exc))
    if not entries and not args.status:
        raise SystemExit("Nothing to update. Provide --bullet, --text, or --status.")

    if not note_path.exists():
        raise SystemExit(
            f"No such note: {note_path}. Create it first with create_memory_note.py."
        )

    with FileLock(note_path):
        content = note_path.read_text(encoding="utf-8")
        updated = content
        if entries:
            updated = upsert_section(
                updated,
                SECTION_TITLES[args.section],
                entries,
                args.allow_duplicates,
            )
        status_changed = bool(
            args.status and not re.search(rf"^status:\s*{re.escape(args.status)}\s*$", content, flags=re.MULTILINE)
        )
        if not status_changed and updated == content:
            print(f"UNCHANGED {note_path}")
            return 0
        updated = update_frontmatter(updated, timestamp, args.status)
        atomic_write(note_path, updated)

    print(f"UPDATED {note_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
