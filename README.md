# Conversation Memory Skill

[![Agent Skills](https://img.shields.io/badge/Format-Agent%20Skills-8A2BE2)](https://github.com/elvuel/conversation-memory-skill)
[![Harnesses](https://img.shields.io/badge/Harnesses-Codex%20%7C%20Claude%20%7C%20Cline%20%7C%20dsh%20%7C%20WorkBuddy%20%7C%20Continue-2ea44f)](https://github.com/elvuel/conversation-memory-skill)
[![Conversation Memory](https://img.shields.io/badge/Purpose-Conversation%20Memory-1f6feb)](https://github.com/elvuel/conversation-memory-skill)
[![Sensitive Data Redaction](https://img.shields.io/badge/Sensitive%20Data-Redacted-b60205)](https://github.com/elvuel/conversation-memory-skill)
[![Last Commit](https://img.shields.io/github/last-commit/elvuel/conversation-memory-skill)](https://github.com/elvuel/conversation-memory-skill/commits/main)
[![GitHub Stars](https://img.shields.io/github/stars/elvuel/conversation-memory-skill?style=social)](https://github.com/elvuel/conversation-memory-skill)

> **English**: A cross-harness skill that captures the behavior-changing parts of a working conversation and saves them as reusable Markdown notes for replay, knowledge capture, audit trails, and later handoff.
>
> **中文**：一个跨 harness 的技能，用来把对话中真正影响执行结果的关键步骤、决策、验证和证据沉淀为可复用的 Markdown 记录，方便后续重现、知识复用、留痕与交接。

A skill for capturing the behavior-changing parts of a conversation and saving them as reusable Markdown notes.

Works with Codex, Claude Code, Cline, DeepSeek Harness (`dsh`), and WorkBuddy, which all read the same `SKILL.md` format, plus Continue through a rules-file adapter.

Switching harness mid-task prints a warning if a note with the same title already exists elsewhere, so one task does not silently split across two files.

## Quick Start

Use this skill when you want your agent to keep a durable task note automatically while working.

### 0. Install the bundle

The repo is the bundle. Copy it into the harness's skill directory:

```powershell
# Claude Code, per project
New-Item -ItemType Directory -Force .claude/skills | Out-Null
Copy-Item -Recurse . .claude/skills/conversation-memory

# Claude Code, global
Copy-Item -Recurse . "$HOME/.claude/skills/conversation-memory"
```

Other harnesses: Codex `.agents/skills/conversation-memory/`, Cline `.cline/skills/conversation-memory/`, dsh `.dsh/skills/conversation-memory/`, WorkBuddy `~/.workbuddy/skills/conversation-memory/` (home only, no per-repo option). Continue has no skill format: copy `references/continue-rule.md` to `.continue/rules/conversation-memory.md`. Full table in `references/harnesses.md`.

### 1. Ask the agent normally

```text
Help me build a TODO web app with React and TypeScript.
Please automatically record the key steps, decisions, validation results,
and reusable conclusions for later replay and knowledge reuse.
```

### 2. Let the skill capture the task note

By default, the skill will create or reuse a note under the current workspace, in the directory for the active harness:

```text
<workspace>/.codex/memories/      Codex
<workspace>/.claude/memory/       Claude Code
<workspace>/.cline/memory/        Cline
<workspace>/.dsh/memory/          DeepSeek Harness
<workspace>/.workbuddy/memory/    WorkBuddy
<workspace>/.continue/memory/     Continue
<workspace>/.agent-memory/        unknown harness
```

See `references/harnesses.md` for the full table and for where to install the skill bundle in each harness.

### 3. Expect the note to capture only durable changes

The note records:

- objective and success bar;
- constraints and scope changes;
- decisions that changed implementation direction;
- commands, files, outputs, and validations;
- risks, open questions, and reuse guidance.

The note does **not** keep raw secrets, passwords, tokens, card numbers, or other sensitive values.

## What It Does

- creates a neutral memory note early in a task;
- reuses the same note when the same task continues;
- asks the user to choose when more than one existing note looks like a valid match;
- records durable steps, decisions, validations, risks, and reusable takeaways;
- prefers append-first updates over rewriting old history;
- avoids chat noise and redacts sensitive values;
- detects common sensitive values such as passwords, card numbers, tokens, and API keys;
- refuses raw writes when sensitive values are detected, and only saves the redacted form after explicit confirmation;
- defers classification until the note's eventual use is clear.

## Repository Layout

- `SKILL.md` - skill entrypoint and operating rules
- `agents/openai.yaml` - Codex UI metadata, ignored by other harnesses
- `references/harnesses.md` - per-harness note directory, install path, and Continue adapter
- `references/continue-rule.md` - rules-file adapter for Continue, which has no skill format
- `references/memory-schema.md` - capture rules, note structure, and update mapping
- `scripts/harnesses.py` - harness registry backing the `--harness` flag
- `scripts/note_utils.py` - note matching, frontmatter helpers, and file naming logic
- `scripts/redaction.py` - shared redaction helpers for note content
- `scripts/create_memory_note.py` - creates or resumes a memory note
- `scripts/update_memory_note.py` - appends durable updates to the appropriate section

## Usage

Create or resume a note for the same task:

```powershell
python scripts/create_memory_note.py --title "Issue Reproduction" --workspace D:\projects\some-repo --harness claude
```

Omit `--harness` to use the neutral `.agent-memory/` directory. Pass `--base-dir` to override the harness default. `--harness` takes the lowercase key (`claude`, not `Claude Code`); there is no auto-detection, so it is always a manual flag. An empty or whitespace-only `--base-dir` is treated as not specified and falls back to the harness directory.

Optional flags, not shown above: `--mode {repro,knowledge,audit}` (repeatable; adds `Reproduction Steps` / `Key Takeaways` / `Trace` sections and `modes:` frontmatter), `--slug`, `--path`, and `--status {in-progress,paused,complete}`.

On the update script: `--text` appends a paragraph instead of a bullet, `--replace` swaps a section body instead of appending (use it for `Snapshot`), `--timestamp-prefix` dates the bullet, and `--allow-duplicates` keeps repeats.

### Decide whether notes are committed

Every default note directory is git-ignored, so notes stay local unless you say otherwise. Pick one and put it in the repo: keep notes private and do nothing, or write to `docs/` instead, or add an exception such as `!.claude/memory/shared/` to `.gitignore`. Note that this repo's own `.gitignore` ignores `.codex/` whole while the other six ignore only `<dir>/memory/`; match that asymmetry if you copy the lines.

If sensitive content is detected and you want to save the redacted version explicitly:

```powershell
python scripts/create_memory_note.py --title "password=abc123" --workspace D:\projects\some-repo --allow-redacted-write
```

Append an update:

```powershell
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section effective-steps --bullet "Reproduced the failure locally."
```

Append a timestamped update only when timing matters:

```powershell
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section validation --bullet "Regression test passed after the fix." --timestamp-prefix
```

If sensitive content is detected in an update and you want to save the redacted version explicitly:

```powershell
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section effective-steps --bullet "token=xyz and card=4111 1111 1111 1111 were observed" --allow-redacted-write
```

## Validation

```powershell
python -m py_compile scripts/harnesses.py scripts/note_utils.py scripts/redaction.py scripts/create_memory_note.py scripts/update_memory_note.py
```

The scripts also work when invoked by absolute path from any working directory, including under `python -I`.
