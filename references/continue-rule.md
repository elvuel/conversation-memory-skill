---
name: conversation-memory
description: Capture the behavior-changing parts of the conversation into a durable Markdown note under .continue/memory/.
alwaysApply: true
---

# Conversation Memory

This rule ported from `SKILL.md` for Continue, which has no native skill format.
Install it at `.continue/rules/conversation-memory.md`, or reference it from
`~/.continue/config.yaml` — see `references/harnesses.md`. Continue loads every
`.continue/rules/*.md` file, so this rule is always active.

Write notes to `.continue/memory/YYYY-MM-DD-short-slug.md`.

Rules:

1. Start with a neutral note. Do not infer mode, tags, or audience unless the
   user supplies them.
2. Create the note early, keep its path in context, and tell the user where it
   lives.
3. Reuse the existing note for the same task. Search only inside the current
   workspace. If several notes match, ask which one to continue.
4. Append a durable bullet when the objective changes, a decision closes a
   branch, a command changes state, a bug is found or fixed, validation runs, or
   the task pauses.
5. Capture only durable, behavior-changing facts. Skip small talk and dead ends.
6. Never store raw secrets. Use `[REDACTED:PASSWORD]`, `[REDACTED:CODE]`,
   `[REDACTED:SECRET]`, `[REDACTED:CARD]`, `[REDACTED:KEY]`, `[REDACTED:TOKEN]`,
   and `[REDACTED:URL]`, and confirm the redacted form with the user first.
7. Prefer append-first updates. Do not rewrite older content unless correcting a
   clear error.

Continue has a `run_terminal_command` tool. The scripts live in this skill's
`scripts/` folder; if the bundle was copied into the workspace they are at
`<workspace>/.claude/skills/conversation-memory/scripts/`, run with `python3`
on macOS/Linux or `python` on Windows. When they are not reachable, write and
edit the note file directly with the file tools,
following the nine-section structure: Snapshot, Objective, Constraints,
Effective Steps, Decisions, Commands And Artifacts, Validation, Risks And Open
Questions, Reuse Notes.