#!/usr/bin/env python3
"""Harness registry for conversation memory notes.

Each harness that can load this skill gets one entry describing where the note
directory lives and, when the harness has no native skill format, which adapter
file to install. Only `name` and `base_dir` are read by the scripts; `skill_dir`,
`adapter` and `notes` are documentation. A new harness is a new dict entry plus
a row in both `references/harnesses.md` tables, the Persistent Instruction Files
paragraph, the README badge, README's note-directory block, and a rule adapter if
the harness has no skill format.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Harness:
    name: str
    base_dir: str
    skill_dir: str
    adapter: str | None
    notes: str


HARNESSES: dict[str, Harness] = {
    "codex": Harness(
        name="codex",
        base_dir=".codex/memories",
        skill_dir=".agents/skills",
        adapter=None,
        notes="Codex reads .agents/skills and AGENTS.md.",
    ),
    "claude": Harness(
        name="claude",
        base_dir=".claude/memory",
        skill_dir=".claude/skills",
        adapter=None,
        notes="Claude Code reads .claude/skills and CLAUDE.md.",
    ),
    "cline": Harness(
        name="cline",
        base_dir=".cline/memory",
        skill_dir=".cline/skills",
        adapter=None,
        notes="Cline reads .cline/skills, .clinerules/skills and .claude/skills.",
    ),
    "dsh": Harness(
        name="dsh",
        base_dir=".dsh/memory",
        skill_dir=".dsh/skills",
        adapter=None,
        notes="DeepSeek Harness reads .dsh/skills, .agents/skills, AGENTS.md and CLAUDE.md.",
    ),
    "workbuddy": Harness(
        name="workbuddy",
        base_dir=".workbuddy/memory",
        skill_dir="~/.workbuddy/skills",
        adapter=None,
        notes="WorkBuddy loads skill bundles; it has no documented repo rules file.",
    ),
    "continue": Harness(
        name="continue",
        base_dir=".continue/memory",
        skill_dir=None,
        adapter=".continue/rules/conversation-memory.md",
        notes="Continue has no SKILL.md bundle format; it loads .continue/rules/*.md.",
    ),
    "none": Harness(
        name="none",
        base_dir=".agent-memory",
        skill_dir=None,
        adapter=None,
        notes="No harness detected; use a neutral directory.",
    ),
}


DEFAULT_HARNESS = "none"

# Names a user may pass to --harness. The "none" sentinel stays reachable by
# omitting the flag, so it is kept out of the CLI choices.
HARNESS_NAMES = tuple(name for name in HARNESSES if name != DEFAULT_HARNESS)


def get_harness(name: str | None) -> Harness:
    """Return the harness for `name`.

    An empty or missing name means "not specified" and falls back to the neutral
    harness. A name that was given but is unrecognized is an error, so a typo
    cannot silently redirect notes to the wrong directory.
    """
    if name is None or not name.strip():
        return HARNESSES[DEFAULT_HARNESS]
    key = name.strip().lower()
    if key not in HARNESSES:
        raise KeyError(
            f"Unknown harness {name!r}. Known harnesses: {', '.join(HARNESS_NAMES)}."
        )
    return HARNESSES[key]


def resolve_base_dir(harness: Harness, override: str | None) -> str:
    """Return the note directory, letting an explicit override win.

    An override that is empty after stripping is treated as not specified.
    """
    if override is not None and override.strip():
        return override.strip()
    return harness.base_dir