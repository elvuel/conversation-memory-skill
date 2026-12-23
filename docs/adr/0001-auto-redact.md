# 1. Redact automatically instead of refusing the write

Date: 2026-12-23

## Status

Accepted

## Context

The create and update scripts originally refused a write when a secret was
detected, printed the offending line redacted, and waited for the user to rerun
with `--allow-redacted-write`. Pasting a config file or an error log therefore
lost the whole note for one value, and the refusal path was the only path that
taught users the placeholder list.

## Decision

Redact as the note is written: every secret becomes its `[REDACTED:KIND]`
placeholder, and the script prints one line saying redaction happened. The note
keeps no second trace line, because the placeholder is already the trace.
`--allow-redacted-write` is accepted and ignored.

## Alternatives considered

- Refuse-then-confirm (the old behaviour): safer against accidental loss of a
  value the user wanted verbatim, but it blocks the write and doubles the
  interaction for the common case.
- Redact silently with no notification: loses the one line that tells the user
  a value was dropped, so a needed secret disappears without a signal.

## Consequences

A secret can never reach the file, at the cost that a value the user intended to
keep verbatim must be re-added by hand. The notification line is the only signal
that redaction occurred.