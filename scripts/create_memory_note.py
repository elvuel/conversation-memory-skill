#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# A title with a char outside the console code page (emoji, CJK-ext) used to
# raise UnicodeEncodeError on the RESUMED echo after the write had already
# landed, so a successful note read as a failure.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass

from harnesses import (  # noqa: E402
    HARNESSES,
    HARNESS_NAMES,
    detect_harness,
    get_harness,
    resolve_base_dir,
)
from note_utils import (
    AmbiguousNoteMatchError,
    STATUS_VALUES,
    find_near_title_matches,
    find_same_title_elsewhere,
    format_note_candidates,
    next_unique_note_path,
    now_iso,
    parse_frontmatter,
    replace_frontmatter_value,
    resolve_existing_note,
    slugify,
)
from redaction import contains_sensitive_text, redact_sensitive_text


VALID_MODES = ("repro", "knowledge", "audit")


def _reject_posix_path(label: str, value: str | None) -> None:
    """A WSL-style path on Windows Python silently resolves under the current
    drive (/mnt/d/x -> D:\\mnt\\d\\x), putting notes in the wrong place."""
    if value and sys.platform == "win32" and value.replace("\\", "/").startswith("/"):
        raise SystemExit(
            f"{label} {value!r} looks like a POSIX path but this is Windows Python. "
            "Use the drive form, e.g. D:\\projects\\x, or run the script under WSL."
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create or resume a conversation memory note with a consistent template.",
    )
    parser.add_argument("--title", help="Human-readable note title")
    parser.add_argument(
        "--list",
        action="store_true",
        help="List notes in the resolved directory (name, status, updated_at, lines, title) and exit",
    )
    parser.add_argument(
        "--mode",
        action="append",
        choices=VALID_MODES,
        help="Optional explicit mode metadata. Repeat to include multiple modes.",
    )
    parser.add_argument("--slug", help="Optional file slug override")
    parser.add_argument("--path", help="Optional explicit note path")
    parser.add_argument(
        "--workspace",
        default=str(Path.cwd()),
        help="Workspace root used when --path is not provided",
    )
    parser.add_argument(
        "--harness",
        choices=HARNESS_NAMES,
        help="Target harness. Selects the default note directory.",
    )
    parser.add_argument(
        "--base-dir",
        help="Directory for generated notes, relative to the workspace or "
        "absolute. Overrides the harness default.",
    )
    parser.add_argument(
        "--status",
        default="in-progress",
        choices=STATUS_VALUES,
        help="Status stored in frontmatter. Defaults to in-progress.",
    )
    parser.add_argument(
        "--allow-redacted-write",
        action="store_true",
        help="Deprecated: redaction is automatic; the flag is accepted and ignored.",
    )
    return parser.parse_args()


def render_note(title: str, modes: list[str] | None, status: str, timestamp: str) -> str:
    frontmatter_lines = [
        "---",
        f"title: {title}",
        f"status: {status}",
        f"created_at: {timestamp}",
        f"updated_at: {timestamp}",
    ]
    if modes:
        frontmatter_lines.append("modes:")
        frontmatter_lines.extend(f"  - {mode}" for mode in modes)
    frontmatter_lines.append("---")

    # Only the three sections a note almost always fills are pre-created.
    # update_memory_note.py appends any other section on first use, so a note
    # abandoned early does not leave eight empty headers behind.
    # Snapshot carries a prompt line, not an empty header. It is the first thing
    # a stranger reads on handoff, and nothing else in the loop fills it.
    sections = [
        "## Snapshot\n- <one line: what is true right now>\n",
        "## Objective\n",
        "## Effective Steps\n",
    ]

    if modes:
        if "repro" in modes:
            sections.insert(3, "## Reproduction Steps\n- Preconditions:\n- Steps:\n- Observed result:\n")
        if "knowledge" in modes:
            sections.append("## Key Takeaways\n- \n")
        if "audit" in modes:
            sections.append("## Trace\n- Request:\n- Actions:\n- Evidence:\n")

    return "\n".join(frontmatter_lines) + "\n\n" + f"# {title}\n\n" + "\n".join(sections)


def refresh_existing_note(content: str, timestamp: str, status: str) -> str:
    updated = replace_frontmatter_value(content, "updated_at", timestamp)
    updated = replace_frontmatter_value(updated, "status", status)
    return updated


def _base_dir_for(args: argparse.Namespace) -> tuple[Path, object]:
    workspace = Path(args.workspace).expanduser().resolve()
    # An explicit --harness wins; otherwise detect silently and fall back to the
    # neutral directory when nothing matches.
    harness = get_harness(args.harness or detect_harness())
    base_dir = Path(resolve_base_dir(harness, args.base_dir)).expanduser()
    if not base_dir.is_absolute():
        base_dir = workspace / base_dir
    return base_dir.resolve(), harness


def _list_notes(base_dir: Path) -> int:
    notes = sorted(base_dir.glob("*.md"))
    if not notes:
        print(f"NO NOTES in {base_dir}")
        return 0
    for path in notes:
        try:
            with path.open(encoding="utf-8", newline="") as handle:
                content = handle.read()
        except OSError as exc:
            print(f"{path.name}\t<unreadable: {exc}>")
            continue
        meta = parse_frontmatter(content)
        print(
            f"{path.name}\t{meta.get('status', '?')}\t{meta.get('updated_at', '?')}\t"
            f"{content.count(chr(10)) + 1}\t{meta.get('title', path.stem)}"
        )
    return 0


def main() -> int:
    args = parse_args()
    modes = args.mode or None

    if args.list:
        base = (
            Path(args.path).expanduser().resolve().parent
            if args.path
            else _base_dir_for(args)[0]
        )
        return _list_notes(base)

    if not args.title:
        raise SystemExit("--title is required unless --list is given.")

    # Auto-Redact: the secret never reaches the file, and the user gets one line
    # saying it happened. Refuse-then-confirm made a paste of a config file fail
    # the whole write for one value.
    safe_title = redact_sensitive_text(args.title)
    if contains_sensitive_text(args.title):
        print("REDACTED sensitive value(s) replaced with placeholders in the title.")

    # Slug from the redacted title: the filename is part of the note directory, so
    # a raw secret in the title must not survive into it.
    slug = args.slug or slugify(safe_title)
    timestamp = now_iso()

    matched_title: str | None = None
    _reject_posix_path("--path", args.path)
    _reject_posix_path("--workspace", args.workspace)
    _reject_posix_path("--base-dir", args.base_dir)

    if args.path:
        note_path = Path(args.path).expanduser().resolve()
        note_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        workspace = Path(args.workspace).expanduser().resolve()
        base_dir, harness = _base_dir_for(args)
        try:
            base_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise SystemExit(f"Cannot create note directory {base_dir}: {exc}")
        try:
            existing = resolve_existing_note(base_dir, safe_title)
        except AmbiguousNoteMatchError as exc:
            raise SystemExit(str(exc))

        if existing:
            note_path = existing.path
        else:
            near = find_near_title_matches(base_dir, safe_title)
            if len(near) == 1:
                note_path = near[0].path
                matched_title = near[0].title
            elif len(near) > 1:
                raise SystemExit(
                    "Multiple notes look like this task. Choose one with --path:\n"
                    f"{format_note_candidates(near)}"
                )
            else:
                note_path = next_unique_note_path(base_dir, slug, today=timestamp[:10])

        other_dirs = [
            (workspace / item.base_dir).resolve()
            for item in HARNESSES.values()
            if item.name != harness.name
        ]
        elsewhere = find_same_title_elsewhere(safe_title, other_dirs, base_dir)
        if elsewhere:
            print(
                "WARNING a note with this title already exists under another harness "
                f"directory: {', '.join(str(p) for p in elsewhere)}. "
                "Continue that note instead: rerun with --path <that path>, or delete "
                "the file just created.",
                file=sys.stderr,
            )

    if note_path.exists():
        with note_path.open(encoding="utf-8", newline="") as handle:
            content = handle.read()
        # open() with newline="", not Path.write_text(newline=): that argument
        # only exists from 3.10, and the floor here is 3.9.
        with note_path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(refresh_existing_note(content, timestamp, args.status))
        if matched_title and matched_title != safe_title:
            print(f"RESUMED {note_path} (matched existing title: {matched_title!r})")
        else:
            print(f"RESUMED {note_path}")
        return 0

    with note_path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(render_note(safe_title, modes, args.status, timestamp))
    print(f"CREATED {note_path}")
    # Printing the update command with the path baked in removes the need to
    # retype a long absolute path on every append.
    # The path is absolute and the section list is inline: a relative
    # `scripts/...` failed the moment it was pasted from the workspace cwd, which
    # is where the user actually is.
    updater = Path(__file__).resolve().with_name("update_memory_note.py")
    # sys.executable, not a bare "python": on macOS/Linux there is often no
    # `python`, and the printed line is the one command the user pastes.
    # The placeholder is quoted too, because an unquoted <text> is a redirect.
    print(
        f"NEXT \"{sys.executable}\" \"{updater}\" --path \"{note_path}\" "
        "--section effective-steps --bullet \"<text>\""
    )
    print(
        "SECTIONS "
        + "|".join(
            (
                "snapshot",
                "objective",
                "constraints",
                "effective-steps",
                "reproduction-steps",
                "decisions",
                "commands-and-artifacts",
                "validation",
                "risks-and-open-questions",
                "reuse-notes",
                "key-takeaways",
                "trace",
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
