#!/usr/bin/env python3
"""Cross-platform smoke tests for the conversation-memory scripts.

Run with `python -m unittest discover -s tests` (or `python3` on POSIX).
These cover the behaviours the DRILL QA rounds fixed, so a regression on any
OS shows up here instead of in a user's note.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from note_utils import (  # noqa: E402
    parse_frontmatter,
    replace_frontmatter_value,
    slugify,
)
from redaction import redact_sensitive_text  # noqa: E402
from update_memory_note import FileLock, upsert_section  # noqa: E402


class SlugifyTests(unittest.TestCase):
    def test_cjk_titles_stay_distinct(self):
        self.assertNotEqual(slugify("登录修复"), slugify("部署到预发"))
        self.assertIn("登录修复", slugify("登录修复"))

    def test_ascii_and_empty(self):
        self.assertEqual(slugify("Fix Login Bug"), "fix-login-bug")
        self.assertEqual(slugify("  "), "memory-note")


class FrontmatterTests(unittest.TestCase):
    def test_empty_value_keeps_next_key(self):
        src = "---\ntitle:\nstatus: complete\n---\nbody\n"
        out = replace_frontmatter_value(src, "title", "Fixed")
        self.assertIn("status: complete", out)
        self.assertIn("title: Fixed", out)

    def test_missing_key_inserted_before_closing_delimiter(self):
        out = replace_frontmatter_value("---\ntitle: T\n---\nbody\n", "updated_at", "X")
        self.assertLess(out.index("updated_at: X"), out.rindex("---"))

    def test_crlf_not_eaten(self):
        src = "---\r\ntitle: T\r\nstatus: in-progress\r\n---\r\nbody\r\n"
        out = replace_frontmatter_value(src, "status", "complete")
        self.assertIn("status: complete\r\n", out)
        self.assertNotIn("complete\n", out.replace("complete\r\n", ""))

    def test_parse_bom_and_crlf(self):
        self.assertEqual(parse_frontmatter("﻿---\ntitle: T\n---\nb\n"), {"title": "T"})
        self.assertEqual(parse_frontmatter("---\r\ntitle: T\r\n---\r\nb\r\n"), {"title": "T"})


class UpsertSectionTests(unittest.TestCase):
    def test_bullets_stay_contiguous_and_indented(self):
        content = "## Effective Steps\n- a\n"
        out = upsert_section(content, "Effective Steps", ["- b"], False)
        out = upsert_section(out, "Effective Steps", ["  - nested"], False)
        self.assertIn("- a\n- b\n  - nested\n", out)

    def test_replace_swaps_body(self):
        content = "## Snapshot\n- old\n\n## Objective\n"
        out = upsert_section(content, "Snapshot", ["- new"], False, True)
        self.assertIn("- new", out)
        self.assertNotIn("- old", out)
        self.assertIn("## Objective", out)

    def test_fence_not_treated_as_heading(self):
        content = "## Trace\n```bash\n## not a heading\n```\n\n## Objective\n"
        out = upsert_section(content, "Trace", ["- after"], False)
        self.assertIn("```\n\n- after\n", out)
        self.assertIn("## Objective", out)

    def test_crlf_file_gains_crlf_lines(self):
        content = "## Effective Steps\r\n- a\r\n"
        out = upsert_section(content, "Effective Steps", ["- b"], False)
        self.assertIn("- a\r\n- b\r\n", out)


class RedactionTests(unittest.TestCase):
    def test_common_shapes_caught(self):
        for src in (
            "the password is hunter2",
            '"password": "hunter2"',
            "GITHUB_TOKEN=ghp_xxxxxxxxxxxx",
            "card=4111 1111 1111 1111",
            "mongodb://admin:s3cr3t@10.0.0.5:27017/db",
        ):
            self.assertNotEqual(redact_sensitive_text(src), src, src)

    def test_order_id_survives(self):
        self.assertEqual(redact_sensitive_text("order 1234567890123452"), "order 1234567890123452")


class FileLockTests(unittest.TestCase):
    def test_owned_unlink_and_stale_reclaim(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "n.md"
            target.write_text("x")
            lock = FileLock(target)
            lock.lock_path.write_text("999999")
            with lock:
                self.assertTrue(lock.lock_path.exists())
            self.assertFalse(lock.lock_path.exists())


class EndToEndTests(unittest.TestCase):
    def test_create_update_preserves_crlf_and_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            created = subprocess.run(
                [sys.executable, str(SCRIPTS / "create_memory_note.py"),
                 "--title", "E2E", "--workspace", str(ws), "--harness", "claude"],
                capture_output=True, text=True,
            )
            self.assertEqual(created.returncode, 0, created.stderr)
            notes = list((ws / ".claude" / "memory").glob("*.md"))
            self.assertEqual(len(notes), 1)
            note = notes[0]
            raw = note.read_bytes()
            self.assertTrue(raw.startswith(b"---"))
            updated = subprocess.run(
                [sys.executable, str(SCRIPTS / "update_memory_note.py"),
                 "--path", str(note), "--section", "effective-steps", "--bullet", "one"],
                capture_output=True, text=True,
            )
            self.assertEqual(updated.returncode, 0, updated.stderr)
            with note.open(encoding="utf-8", newline="") as handle:
                text = handle.read()
            self.assertIn("- one\n", text)
            self.assertNotIn("\r", text)


if __name__ == "__main__":
    unittest.main()