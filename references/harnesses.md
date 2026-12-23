# Harness Support

The skill body is harness-neutral. Only two things vary per harness: where notes
are written, and where the skill bundle is installed.

`scripts/harnesses.py` is the machine-readable version of the Note Directory table. Its `skill_dir`, `adapter` and `notes` fields are documentation only — no script reads them, so this page and the registry must be edited together.

`--harness` takes the lowercase key, not the display name in the left column: `claude`, not `Claude Code`; `dsh`, not `DeepSeek Harness`. There is no harness auto-detection; omitting the flag writes to `.agent-memory/`.

## Note Directory

| Harness | Note directory |
| --- | --- |
| Codex | `.codex/memories/` |
| Claude Code | `.claude/memory/` |
| Cline | `.cline/memory/` |
| DeepSeek Harness (`dsh`) | `.dsh/memory/` |
| WorkBuddy | `.workbuddy/memory/` |
| Continue | `.continue/memory/` |
| Unknown | `.agent-memory/` |

Pass `--harness <name>` to `scripts/create_memory_note.py` to select one, or
`--base-dir` to override the table entirely.

## Skill Install Path

| Harness | Install the bundle at |
| --- | --- |
| Codex | `.agents/skills/conversation-memory/` or `~/.agents/skills/` |
| Claude Code | `.claude/skills/conversation-memory/` or `~/.claude/skills/` |
| Cline | `.cline/skills/conversation-memory/` or `~/.cline/skills/` |
| DeepSeek Harness | `.dsh/skills/conversation-memory/` or `~/.dsh/skills/` |
| WorkBuddy | `~/.workbuddy/skills/conversation-memory/` |
| Continue | no skill format; see below |

Codex, Claude Code, Cline, DeepSeek Harness, and WorkBuddy all read the same
`SKILL.md` format, so one copy of the bundle works for four of them; WorkBuddy
reads only its home directory, so its copy must live in `~/.workbuddy/skills/`
and cannot be versioned per repo. Cline also reads `.clinerules/skills/` and
`.claude/skills/`. DeepSeek Harness also reads `.agents/skills/`.

## Continue

Continue has no `SKILL.md` bundle format, though it does expose a `read_skill`
tool. It loads Markdown rules from `.continue/rules/`.
Copy `references/continue-rule.md` to `.continue/rules/conversation-memory.md`.
That file carries the `alwaysApply: true` frontmatter Continue expects and
inlines the note structure, because the copied rule file cannot resolve this
repo's relative paths. Continue's `run_terminal_command` tool can still run the
Python scripts when they are reachable from the workspace.

To share one copy across projects, reference it from `~/.continue/config.yaml`:

```yaml
rules:
  - uses: file:///absolute/path/to/this/repo/references/continue-rule.md
```

## Persistent Instruction Files

Only Continue loads a rule file automatically (`alwaysApply: true`); the other
five invoke this skill by description match or by name. If you also want the capture
habit to apply without invoking the skill, add a line to the harness's own
instruction file: `AGENTS.md` for Codex, DeepSeek Harness, Cline, and most
others; `CLAUDE.md` for Claude Code. DeepSeek Harness loads both.

## Uncertain

- WorkBuddy has no documented repo-level rules file. Community repos use a loose
  `workbuddy.md`, but that is convention, not a documented load path.
- Cline's support for a single-file `.clinerules` is undocumented in current
  docs, which describe rule directories.
- Continue's global rule mechanism is `config.yaml`, not a global rules
  directory.
- Cline's `.clinerules/skills/` and `.claude/skills/` load paths are asserted
  above but not sourced.
- DeepSeek Harness's `.agents/skills/` load path is asserted above but not
  sourced.