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

# See create_memory_note.py: never let a console code page turn a landed write
# into a reported failure.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

from note_utils import STATUS_VALUES, now_iso, parse_frontmatter, replace_frontmatter_value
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
        timeout_seconds: float = 20.0,
        poll_seconds: float = 0.1,
        stale_after_seconds: float = 15.0,
    ):
        self.lock_path = target.with_suffix(target.suffix + ".lock")
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self.stale_after_seconds = stale_after_seconds
        self.fd: int | None = None
        self.owner_pid: int = 0

    def _is_stale(self) -> bool:
        """True when the lock was left behind by a process that no longer holds it."""
        try:
            age = time.time() - self.lock_path.stat().st_mtime
        except OSError:
            return False
        # A remote clock ahead of ours makes age negative; that is not evidence
        # of staleness, and on a shared drive a live lock could be reclaimed.
        if age < -self.stale_after_seconds:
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
            # On win32 os.kill(pid, 0) raises OSError [WinError 87] for a dead
            # process, not ProcessLookupError, so the branch above never fired
            # and a crashed writer's lock survived until the mtime rule.
            if sys.platform == "win32":
                return True
            return False
        return False

    def __enter__(self) -> "FileLock":
        deadline = time.time() + self.timeout_seconds
        while True:
            try:
                self.fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                self.owner_pid = os.getpid()
                os.write(self.fd, str(self.owner_pid).encode("utf-8"))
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
                    raise SystemExit(
                        f"Timed out waiting for lock: {self.lock_path}. "
                        "If no other update is running, delete the lock file and retry."
                    )
                time.sleep(self.poll_seconds)

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        # Unlink only our own lock. A stale lock reclaimed by another process
        # was deleted by us on exit, letting a third writer in concurrently.
        try:
            if self.lock_path.read_text(encoding="utf-8").strip() == str(self.owner_pid):
                self.lock_path.unlink()
        except OSError:
            pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append durable updates into a conversation memory note.",
    )
    parser.add_argument("--path", required=True, help="Path to the memory note")
    parser.add_argument(
        "--section",
        choices=tuple(SECTION_TITLES.keys()),
        help="Target section slug. Omit to change only --status.",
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
        "--replace",
        action="store_true",
        help="Replace the section body instead of appending. Use for Snapshot.",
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
        try:
            os.replace(temp_name, path)
        except PermissionError:
            # win32 refuses a rename over a file another process holds; POSIX
            # overwrites unconditionally, so this is a Windows-only message.
            raise SystemExit(
                f"Cannot replace {path}: it is open in another program. Close it and rerun."
            )
    except BaseException:
        try:
            handle.close()
        except OSError:
            pass
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    # mkstemp creates the temp at 0600 and os.replace carries that mode over, so
    # on a shared POSIX dir every note became owner-only. Restore the default.
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o644 & ~0o022)
        except OSError:
            pass
    try:
        dfd = os.open(str(path.parent), os.O_RDONLY)
        os.fsync(dfd)
        dfd.close()
    except OSError:
        pass


def update_frontmatter(content: str, timestamp: str, status: str | None) -> str:
    updated = replace_frontmatter_value(content, "updated_at", timestamp)
    # No presence guard: replace_frontmatter_value now inserts a missing key, and
    # the old search skipped it, so --status never landed on a hand-edited note.
    if status:
        updated = replace_frontmatter_value(updated, "status", status)
    return updated


def build_entries(args: argparse.Namespace, timestamp: str) -> list[str]:
    entries: list[str] = []
    prefix = f"[{timestamp}] " if args.timestamp_prefix else ""
    refused = 0
    for bullet in args.bullet:
        # Accept an already-dashed bullet so "- Outputs:" does not become "- - Outputs:".
        # The leading indent is kept: stripping it flattened every sub-bullet to
        # top level, so a nested detail could not be appended at all.
        indent = re.match(r"^[ \t]+", bullet)
        indent = indent.group(0) if indent else ""
        bare_bullet = re.sub(r"^\s*[-*]\s+", "", bullet)
        try:
            safe_bullet = require_safe_or_confirmed(
                bare_bullet,
                allow_redacted_write=args.allow_redacted_write,
                field_name="bullet",
            )
        except SensitiveContentError:
            refused += 1
            continue
        entries.append(f"{indent}- {prefix}{safe_bullet}".rstrip())
    if args.text:
        try:
            block = require_safe_or_confirmed(
                args.text.rstrip(),
                allow_redacted_write=args.allow_redacted_write,
                field_name="text",
            )
        except SensitiveContentError:
            refused += 1
            block = None
        if block is not None:
            if prefix:
                block = prefix + block
            entries.append(block)
    if refused and entries:
        print(
            f"WARNING {refused} item(s) in this call held sensitive content and were "
            f"dropped; {len(entries)} were written.",
            file=sys.stderr,
        )
    if refused and not entries:
        # Refusing one bullet used to discard the clean ones silently, and the
        # user was never told how much of the call was lost.
        raise SensitiveContentError(
            f"Sensitive content detected; refusing raw write. {refused} item(s) in "
            "this call were not written. Rerun with --allow-redacted-write to save "
            "the redacted form."
        )
    return entries


def _fence_aware_end(content: str, start: int) -> int:
    """Index just past the last fenced line before the next real heading.

    The lookahead `(?=^##\\s+)` cannot tell a heading from a line inside a code
    block, so a bullet appended to `Trace` landed between the fence and its own
    contents when the block held a line starting with `## `.
    """
    in_fence = False
    offset = 0
    for line in content[start:].splitlines(keepends=True):
        if not in_fence and re.match(r"^##\s+", line):
            break
        # Fence lines count toward the offset even though they are skipped as
        # boundaries; dropping them put the section end inside the fence.
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
        offset += len(line)
    return start + offset


def upsert_section(
    content: str,
    title: str,
    entries: list[str],
    allow_duplicates: bool,
    replace: bool = False,
) -> str:
    """Append entries to a section, preserving the section's existing formatting.

    The body is kept verbatim and additions are placed after it, so blank lines,
    nested bullets and fenced blocks survive every update. A blank line is
    re-established before the next heading so sections stay separated.

    A blank line is inserted only when the section does not already end in a
    list. Appending unconditionally doubled the file: every write left a trailing
    blank that became the next bullet's separator, so 15 bullets cost 30 lines.

    `replace` swaps the body instead of appending. Snapshot is a summary of
    current state and was meant to be rewritten in place, but no code path could
    do it, so it accumulated as a log of superseded summaries.
    """
    # New lines adopt the file's dominant ending. Joining with a bare "\n" made
    # every append to a CRLF note mix endings, so git and Windows editors saw
    # half the file as changed.
    eol = "\r\n" if content.count("\r\n") * 2 > content.count("\n") else "\n"
    heading = re.compile(
        rf"^##[ \t]+{re.escape(title)}[ \t]*\r?$", re.IGNORECASE | re.MULTILINE
    )
    match = heading.search(content)
    if match:
        # Consume the heading's line break. body_start at the "\n" glued the first
        # entry onto the heading under --replace.
        body_start = match.end()
        if content[body_start : body_start + 1] == "\r":
            body_start += 1
        if content[body_start : body_start + 1] == "\n":
            body_start += 1
        body_end = _fence_aware_end(content, body_start)
        body = content[body_start:body_end]
        if replace:
            return content[:body_start] + eol.join(entries) + eol * 2 + content[body_end:]
        existing = {line.rstrip() for line in body.splitlines()}
        existing.add(body.strip())
        additions = [
            entry
            for entry in entries
            if allow_duplicates or entry.rstrip() not in existing
        ]
        if not additions:
            return content
        stripped = body.rstrip("\r\n")
        if not stripped:
            sep = eol
        else:
            last = stripped.splitlines()[-1].lstrip()
            # Continuing a list needs one newline, not none: the old gap of ""
            # glued every appended bullet onto the previous one.
            sep = eol if last.startswith(("-", "*", "+", ">")) else eol * 2
        new_body = stripped + sep + eol.join(additions) + eol * 2
        return content[:body_start] + new_body + content[body_end:]

    append_block = f"## {title}{eol}{eol}" + eol.join(entries) + eol
    return content.rstrip("\r\n") + eol * 2 + append_block + eol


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
    if not args.section and entries:
        raise SystemExit("--section is required when appending bullets or text.")

    if not note_path.exists():
        raise SystemExit(
            f"No such note: {note_path}. Create it first with create_memory_note.py."
        )

    with FileLock(note_path):
        with note_path.open(encoding="utf-8", newline="") as handle:
            content = handle.read()
        updated = content
        if entries:
            updated = upsert_section(
                updated,
                SECTION_TITLES[args.section],
                entries,
                args.allow_duplicates,
                args.replace,
            )
        # Scan the frontmatter block, not the whole file: a `status: complete`
        # line inside a fenced block used to suppress the update.
        status_changed = bool(
            args.status and parse_frontmatter(content).get("status") != args.status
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
