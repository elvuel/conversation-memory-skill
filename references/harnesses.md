# Harness Support

The skill body is harness-neutral. Only two things vary per harness: where notes
are written, and where the skill bundle is installed.

`scripts/harnesses.py` is the machine-readable version of this table.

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
`SKILL.md` format, so one copy of the bundle works for all five. Cline also
reads `.clinerules/skills/` and `.claude/skills/`. DeepSeek Harness also reads
`.agents/skills/`.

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

None of these harnesses reads a rules file automatically for this skill; the
skill is invoked by description match or by name. If you also want the capture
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