# Conversation Memory Skill

A cross-harness skill that turns the behavior-changing parts of a conversation into one durable Markdown **Memory Note** per task, written by scripts into a **Note Directory**.

## Language

**Memory Note**:
The single Markdown file that holds everything worth remembering about one **Task**. One note per task, never per session.
_Avoid_: journal, log, diary, record file

**Task**:
The unit of work a **Memory Note** tracks. A task ends at a **Task Boundary**, not when the conversation does.
_Avoid_: session, thread, chat, ticket

**Task Boundary**:
The event that closes a **Task**: it is complete, explicitly paused, or abandoned. Crossing it is what makes a note stop growing.
_Avoid_: end, finish line, close

**Material Event**:
A moment in the conversation that changes what a later reader must do or believe: a decision, a constraint, a corrected assumption, a command that worked. Only material events are recorded.
_Avoid_: event, update, change, highlight

**Capture Bar**:
The test a candidate line must pass to enter a **Memory Note**: would a fresh reader act differently because of it? Lines that fail are not written.
_Avoid_: filter, threshold, rule

**Recall**:
Reading a **Memory Note** back at the start of a **Task** so the agent resumes instead of re-deriving. Recall is a read, never a write.
_Avoid_: load, retrieve, context injection

**Always-Mode**:
A state in which the skill records **Material Events** without being asked each time. Entered by an explicit phrase such as "接着记", not by default.
_Avoid_: auto-capture, silent mode, always-on

**Auto-Redact**:
Replacing a secret with its placeholder as the note is written, and telling the user in one line that it happened, instead of refusing the write and asking first.
_Avoid_: refuse-then-confirm, redact-on-request

**Placeholder**:
The fixed token that stands in for a redacted secret, of the form `[REDACTED:KIND]`. A placeholder is part of the note's content, not a marker to be cleaned up later.
_Avoid_: mask, token, stub

**Harness**:
The agent tool running the skill (Claude Code, Codex, Cline, dsh, WorkBuddy, Continue). A harness decides where notes live, not what they contain.
_Avoid_: host, client, IDE, agent

**Note Directory**:
The directory a **Harness** resolves for notes, by destination precedence. Its default is private to the user; sharing is a separate, deliberate act.
_Avoid_: notes folder, memory dir, store

**Destination**:
The resolved location of a **Memory Note**, chosen by precedence over harness, explicit path, and default. Stated once per task, then reused.
_Avoid_: target, output path, location