#!/usr/bin/env python3
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


STATUS_VALUES = ("in-progress", "paused", "complete")
DATE_PREFIX_PATTERN = r"\d{4}-\d{2}-\d{2}"


@dataclass(frozen=True)
class NoteMetadata:
    path: Path
    title: str | None
    status: str | None
    updated_at: str | None


class AmbiguousNoteMatchError(ValueError):
    pass


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def slugify(text: str) -> str:
    slug = text.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    return slug or "memory-note"


FRONTMATTER_PATTERN = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


def replace_frontmatter_value(content: str, key: str, value: str) -> str:
    """Replace a key inside the frontmatter block only.

    Scoping matters: an unscoped multiline search would rewrite a body line such
    as a `status: complete` inside a fenced code block.
    """
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return content
    block = match.group(0)
    pattern = re.compile(rf"^({re.escape(key)}:\s*).*$", re.MULTILINE)
    return content[: match.start()] + pattern.sub(
        lambda m: f"{m.group(1)}{value}", block, count=1
    ) + content[match.end() :]


def has_frontmatter_key(content: str, key: str) -> bool:
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return False
    return re.search(rf"^{re.escape(key)}:", match.group(0), re.MULTILINE) is not None


def parse_frontmatter(content: str) -> dict[str, str]:
    # A leading BOM would otherwise hide the opening delimiter and make resume
    # miss an existing note, silently forking a second one.
    if content.startswith("\ufeff"):
        content = content[1:]
    if not content.startswith("---\n"):
        return {}
    end_index = content.find("\n---\n", 4)
    if end_index == -1:
        return {}
    block = content[4:end_index]
    parsed: dict[str, str] = {}
    for line in block.splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue
        parsed[match.group(1)] = match.group(2).strip()
    return parsed


def read_note_metadata(path: Path) -> NoteMetadata:
    content = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(content)
    return NoteMetadata(
        path=path,
        title=frontmatter.get("title") or None,
        status=frontmatter.get("status") or None,
        updated_at=frontmatter.get("updated_at") or None,
    )


def iter_note_files(base_dir: Path) -> list[Path]:
    if not base_dir.exists():
        return []
    return sorted(path for path in base_dir.glob("*.md") if path.is_file())


def find_exact_title_matches(base_dir: Path, title: str) -> list[NoteMetadata]:
    matches: list[NoteMetadata] = []
    for note_path in iter_note_files(base_dir):
        metadata = read_note_metadata(note_path)
        if metadata.title == title:
            matches.append(metadata)
    return sorted(matches, key=lambda item: item.path.name)


def format_note_candidates(candidates: list[NoteMetadata]) -> str:
    lines = []
    for candidate in candidates:
        status = candidate.status or "unknown"
        title = candidate.title or "<missing-title>"
        updated_at = candidate.updated_at or "<missing-updated_at>"
        lines.append(f"- {candidate.path} | status={status} | updated_at={updated_at} | title={title}")
    return "\n".join(lines)


def _title_tokens(text: str) -> list[str]:
    return [token for token in re.split(r"[^a-z0-9]+", text.lower()) if len(token) >= 3]


def _titles_match(left: str, right: str) -> bool:
    """True when two titles share most of their meaningful words.

    Substring comparison is too weak for real paraphrases: "fix-login-bug" and
    "fixing-the-login-bug" share no substring. Matching on word prefixes catches
    the inflection while still rejecting unrelated titles.
    """
    left_tokens, right_tokens = _title_tokens(left), _title_tokens(right)
    if not left_tokens or not right_tokens:
        return False
    used: set[str] = set()
    pairs = 0
    for left_token in left_tokens:
        for right_token in right_tokens:
            if right_token in used:
                continue
            if (
                left_token == right_token
                or left_token.startswith(right_token)
                or right_token.startswith(left_token)
            ):
                used.add(right_token)
                pairs += 1
                break
    return pairs >= 2 and pairs >= 0.5 * min(len(left_tokens), len(right_tokens))


def find_near_title_matches(base_dir: Path, title: str) -> list[NoteMetadata]:
    """Return notes whose title names the same task as `title`.

    Exact title equality misses the common case, where the same task is named
    slightly differently each time ("Fix login bug" vs "fixing the login bug").
    """
    matches: list[NoteMetadata] = []
    for note_path in iter_note_files(base_dir):
        metadata = read_note_metadata(note_path)
        candidates = [metadata.title or "", note_path.stem]
        if any(_titles_match(title, candidate) for candidate in candidates):
            matches.append(metadata)
    return sorted(matches, key=lambda item: item.path.name)


def resolve_existing_note(base_dir: Path, title: str) -> NoteMetadata | None:
    matches = find_exact_title_matches(base_dir, title)
    if not matches:
        return None
    if len(matches) > 1:
        details = format_note_candidates(matches)
        raise AmbiguousNoteMatchError(
            "Multiple candidate notes match this task. Choose one explicitly with --path:\n"
            f"{details}"
        )
    return matches[0]


def find_same_title_elsewhere(
    title: str, base_dirs: list[Path], exclude_dir: Path
) -> list[Path]:
    """Return notes with this title that live outside `exclude_dir`.

    Searches only the given note directories, not the whole workspace, so a large
    repo with node_modules is not scanned. Used to warn when the active harness
    changed mid-task, which would otherwise fork one task across two notes.
    """
    found: list[Path] = []
    for base_dir in base_dirs:
        for candidate in iter_note_files(base_dir):
            if exclude_dir in candidate.parents:
                continue
            try:
                metadata = read_note_metadata(candidate)
            except (OSError, UnicodeDecodeError):
                continue
            if metadata.title == title:
                found.append(candidate)
    return found


def next_unique_note_path(base_dir: Path, slug: str, *, today: str | None = None) -> Path:
    date_prefix = today or now_iso()[:10]
    base_path = base_dir / f"{date_prefix}-{slug}.md"
    if not base_path.exists():
        return base_path
    suffix = 2
    while True:
        candidate = base_dir / f"{date_prefix}-{slug}-{suffix}.md"
        if not candidate.exists():
            return candidate
        suffix += 1
