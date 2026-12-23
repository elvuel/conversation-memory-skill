---
name: conversation-memory
description: Capture and save the parts of a conversation that changed the work into a reusable Markdown note. Use when the user says remember this, take notes, keep a log or journal, write this down, don't make me repeat myself, save the decisions and evidence, or asks for a running record of a task. Skip one-off answers that need no record.
---

# Conversation Memory

A **memory note** captures only the parts of a conversation that changed the work or are likely to matter later.

1. Start neutral. Do not infer mode, tags, or audience. Pass `--mode` only when the user names the use; it adds `Reproduction Steps`, `Key Takeaways`, or `Trace`.
2. Choose the destination in this order: an existing `notes/` / `runbooks/` / ADR / journal convention in this repo; else the harness directory in `references/harnesses.md`; else `docs/` only if the note will be committed and shared. Every harness directory is git-ignored by default, so a note meant to be shared must go to `docs/` or an explicit `.gitignore` exception.
3. Create the note early and tell the user its path once. The create script prints the next update command with the path baked in; reuse that command instead of retyping the path.
4. Reuse the existing note for the same task. Search only within the current workspace. If multiple notes match, stop and ask which to continue. The cross-harness warning goes to stderr; read it before creating anything, and continue the named note rather than forking a second one. At task start, recall once: read the matched note's `Snapshot`, `Objective` and `Constraints` — not the whole note. To see what exists, run the create script with `--list`.
5. Update on a material event; in Always-Mode (the user said 接着记 / keep recording) update on every material event without asking, and run the updater with `--always` once so `always: true` persists on the note: the objective or constraints change; a decision closes a branch; a command changes repository or environment state; a bug is reproduced, diagnosed, fixed, or ruled out; validation succeeds or fails; the task pauses or is handed off. When in doubt whether an event is material, write it; a spare bullet costs less than a reread.
6. Capture only durable, behavior-changing information: objective and success bar; decisions, approvals and rejected options; commands run, files changed, artifacts produced; errors, root causes, fixes and remaining risks; exact paths, identifiers, dates and versions. Skip small talk, repeated phrasing, and dead ends that never affected execution.
7. Protect sensitive data. Never store a raw secret: the scripts redact automatically as they write and print one line saying it happened; do not ask first and do not add a second trace line. Placeholders are `[REDACTED:PASSWORD]`, `[REDACTED:CODE]`, `[REDACTED:SECRET]`, `[REDACTED:CARD]`, `[REDACTED:KEY]`, `[REDACTED:TOKEN]`, and `[REDACTED:URL]`.
8. Prefer one clean write per material turn over many tiny writes. Append to existing sections; the update script only appends, so rewrite `Snapshot` with `--replace`. Rewrite older content only to correct a clear error.
9. If the user says stop recording, set `--status paused` and stop writing. If the note passes ~400 lines, collapse `Effective Steps` into a dated summary and keep `Decisions`, `Commands And Artifacts`, and `Validation` intact. If two tasks interleave, keep one note per task and name each bullet's task. Do not restate the note in chat; cite the path.
10. Before the final answer, sync the note even if no rule-5 event fired this turn: set `Snapshot` with `--replace`, and pass `--status complete` or `paused` to match the outcome.
11. If a script exits non-zero, or a write is refused, report it in one line and continue the main task unless note capture was the objective.

Create or resume:
`python <skill-dir>/scripts/create_memory_note.py --title "…" [--harness <codex|claude|cline|dsh|workbuddy|continue>] [--path P] [--workspace DIR] [--status in-progress|paused|complete] [--mode repro|knowledge|audit] [--slug S]`
`python <skill-dir>/scripts/create_memory_note.py --list [--path P]` lists notes in the resolved directory. Without `--harness` the script detects the harness from environment and process tree, falling back to `.agent-memory/`.

Append:
`python <skill-dir>/scripts/update_memory_note.py --path P --section <snapshot|objective|constraints|effective-steps|reproduction-steps|decisions|commands-and-artifacts|validation|risks-and-open-questions|reuse-notes|key-takeaways|trace> --bullet "…" [--text "…"] [--replace] [--status …] [--timestamp-prefix] [--allow-duplicates] [--always]`

`--section` takes the hyphenated slug, not the heading. The scripts resolve their own imports, so run them by absolute path from any cwd. Python 3.9+; on macOS/Linux the interpreter is `python3`, on Windows `python`. A read-only `scripts/` is fine — the cache write is skipped silently.

If the harness cannot run Python, write the note directly: frontmatter `title` / `status` / `created_at` / `updated_at`, then `Snapshot`, `Objective`, `Effective Steps`, appending the other sections on first use, per `references/memory-schema.md`.

**Done when:** a stable note exists, the important effective steps and decisions are recorded during the task, and the note reflects the final outcome or the current stopping point.