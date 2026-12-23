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

**Fastest: let the harness do it.** Paste one line into your agent:

> Install the skill from `github.com/elvuel/conversation-memory-skill` into this project's skill directory for you (Claude Code: `.claude/skills/conversation-memory/`; other harnesses: see the table below), copy `SKILL.md`, `references/`, `scripts/` and `GLOSSARY.md`, then tell me the path you wrote to.

The agent resolves the destination, copies the bundle, and reports the path. The commands below are the manual fallback for when you would rather not delegate.

The repo is the bundle. Copy it into the harness's skill directory.

**Windows (PowerShell)** — Claude Code:

```powershell
# per project
New-Item -ItemType Directory -Force .claude/skills/conversation-memory | Out-Null
Copy-Item -Recurse -Force SKILL.md, references, scripts, GLOSSARY.md .claude/skills/conversation-memory/

# global
New-Item -ItemType Directory -Force "$HOME/.claude/skills/conversation-memory" | Out-Null
Copy-Item -Recurse -Force SKILL.md, references, scripts, GLOSSARY.md "$HOME/.claude/skills/conversation-memory/"
```

**macOS / Linux (bash)** — Claude Code:

```bash
# per project
mkdir -p .claude/skills/conversation-memory
cp -R SKILL.md references scripts GLOSSARY.md .claude/skills/conversation-memory/
# global
mkdir -p "$HOME/.claude/skills/conversation-memory"
cp -R SKILL.md references scripts GLOSSARY.md "$HOME/.claude/skills/conversation-memory/"
```

**Other harnesses** — same bundle, different destination. `<SKILL>` is the repo root:

```sh
# Codex (per project)
mkdir -p .agents/skills/conversation-memory && cp -R SKILL.md references scripts GLOSSARY.md .agents/skills/conversation-memory/
# Cline (per project)
mkdir -p .cline/skills/conversation-memory && cp -R SKILL.md references scripts GLOSSARY.md .cline/skills/conversation-memory/
# dsh (per project)
mkdir -p .dsh/skills/conversation-memory && cp -R SKILL.md references scripts GLOSSARY.md .dsh/skills/conversation-memory/
# WorkBuddy (home only, no per-repo option)
mkdir -p "$HOME/.workbuddy/skills/conversation-memory" && cp -R SKILL.md references scripts GLOSSARY.md "$HOME/.workbuddy/skills/conversation-memory/"
# Continue (no skill format: install the rule adapter instead)
mkdir -p .continue/rules && cp references/continue-rule.md .continue/rules/conversation-memory.md
```

PowerShell equivalents: `New-Item -ItemType Directory -Force <dir>` then `Copy-Item -Recurse -Force SKILL.md, references, scripts, GLOSSARY.md <dir>`.

Under WSL, `$HOME` is the Linux home, not `%USERPROFILE%`; a global install run inside WSL is invisible to Windows Claude Code. Run it from Windows, or install into `/mnt/c/...`. Full table in `references/harnesses.md`.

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

## Platforms

- **OS:** Windows, macOS, Linux, and WSL. Nothing in `scripts/` is OS-specific; paths are built with `pathlib`, and notes keep whatever line endings they already had (a CRLF note stays CRLF).
- **Python:** 3.9 or newer. On macOS and Linux the command is usually `python3`; on Windows it is `python`, or `py` if the `python` alias is not on PATH. The `NEXT` line printed by `create_memory_note.py` uses the interpreter that ran it, so it is correct on every platform.
- **Shell:** command blocks are plain commands. The install block above is PowerShell; the POSIX equivalent follows it.
- **Paths:** examples use `D:\projects\some-repo`. Under WSL use `/mnt/d/projects/some-repo`; passing a POSIX path to Windows Python is rejected with a message rather than silently resolved under the current drive.
- **Read-only bundle:** the scripts import from their own directory, so they run from any cwd; a read-only `scripts/` simply skips writing `__pycache__`.
- **CI:** `.github/workflows/qa.yml` runs the suite on Ubuntu 24.04 and Windows under Python 3.12. It is manual (`workflow_dispatch`), not per-push. The macOS leg was dropped: its job cancelled with zero steps run on three consecutive dispatches.

## Usage

Create or resume a note for the same task:

```sh
python scripts/create_memory_note.py --title "Issue Reproduction" --workspace D:\projects\some-repo --harness claude
```

Omit `--harness` to use the neutral `.agent-memory/` directory. Pass `--base-dir` to override the harness default. `--harness` takes the lowercase key (`claude`, not `Claude Code`); there is no auto-detection, so it is always a manual flag. An empty or whitespace-only `--base-dir` is treated as not specified and falls back to the harness directory.

Optional flags, not shown above: `--mode {repro,knowledge,audit}` (repeatable; adds `Reproduction Steps` / `Key Takeaways` / `Trace` sections and `modes:` frontmatter), `--slug`, `--path`, and `--status {in-progress,paused,complete}`.

On the update script: `--text` appends a paragraph instead of a bullet, `--replace` swaps a section body instead of appending (use it for `Snapshot`), `--timestamp-prefix` dates the bullet, and `--allow-duplicates` keeps repeats.

### Decide whether notes are committed

Every default note directory is git-ignored, so notes stay local unless you say otherwise. Pick one and put it in the repo: keep notes private and do nothing, or write to `docs/` instead, or add an exception such as `!.claude/memory/shared/` to `.gitignore`. Note that this repo's own `.gitignore` ignores `.codex/` whole while the other six ignore only `<dir>/memory/`; match that asymmetry if you copy the lines.

Sensitive content is redacted automatically on write; no flag is needed:

```sh
python scripts/create_memory_note.py --title "password=abc123" --workspace D:\projects\some-repo
# the secret is redacted to [REDACTED:PASSWORD] on write; one line reports it
```

Append an update:

```sh
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section effective-steps --bullet "Reproduced the failure locally."
```

Append a timestamped update only when timing matters:

```sh
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section validation --bullet "Regression test passed after the fix." --timestamp-prefix
```

Updates redact the same way, and report the count in one line:

```sh
python scripts/update_memory_note.py --path D:\projects\some-repo\.codex\memories\2026-10-28-issue-reproduction.md --section effective-steps --bullet "token=xyz and card=4111 1111 1111 1111 were observed"
```

## Validation

```sh
python -m py_compile scripts/harnesses.py scripts/note_utils.py scripts/redaction.py scripts/create_memory_note.py scripts/update_memory_note.py
```

The scripts also work when invoked by absolute path from any working directory, including under `python -I`.
