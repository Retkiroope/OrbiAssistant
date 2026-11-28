"""Bug hunt 24 Nov: data files are never wiped by a bad read, app links/paths open and close right,
config.json is written safely, the watcher asks before deleting files outside trusted folders."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import _setup

import chats
import core
import locks
import skills
import usage
import watch


class SafetyFixes(unittest.TestCase):
    def test_broken_chats_file_is_kept_aside_not_overwritten(self):
        d = _setup.temp_dir()
        with mock.patch.object(chats, "FILE", d / "chats.json"):
            chats.FILE.write_text('[{"id": "c1", "msgs": [', encoding="utf-8")    # cut short
            log = chats.ChatLog()
            log.add("user", "hello")
            self.assertEqual(len(list(d.glob("chats_broken_*.json"))), 1)
            self.assertEqual(len(chats.recent()), 1)

    def test_locked_chats_file_is_not_overwritten(self):
        d = _setup.temp_dir()
        with mock.patch.object(chats, "FILE", d / "chats.json"):
            chats.FILE.write_text(json.dumps([{"id": "c1", "msgs": [{"role": "user", "text": "old"}]}]), encoding="utf-8")
            real_open = open

            def busy(path, *a, **k):
                if str(path) == str(chats.FILE) and "r" in (a[0] if a else k.get("mode", "r")):
                    raise PermissionError("OneDrive busy")
                return real_open(path, *a, **k)
            with mock.patch("builtins.open", busy), mock.patch.object(chats.os, "replace", side_effect=PermissionError):
                chats.ChatLog().add("user", "new")
            self.assertIn("old", chats.FILE.read_text(encoding="utf-8"))

    def test_broken_usage_file_is_kept_aside(self):
        d = _setup.temp_dir()
        with mock.patch.object(usage, "FILE", d / "usage.json"):
            usage.FILE.write_text('{"days": {', encoding="utf-8")
            self.assertEqual(usage.opencode_today(), {})          # reading never moves anything
            self.assertTrue(usage.FILE.exists())
            usage.record_opencode("opencode/x")
            self.assertEqual(len(list(d.glob("usage_broken_*.json"))), 1)
            self.assertEqual(usage.opencode_today()["opencode/x"]["answers"], 1)

    def test_memory_not_wiped(self):
        d = _setup.temp_dir()
        with mock.patch.object(skills, "MEMORY_FILE", d / "memory.json"), mock.patch.object(skills, "_share_memory"):
            skills.MEMORY_FILE.write_text(json.dumps(["likes lime"]), encoding="utf-8")
            skills.forget("")                                     # "" is in every note
            self.assertEqual(json.loads(skills.MEMORY_FILE.read_text(encoding="utf-8")), ["likes lime"])
            skills.MEMORY_FILE.write_text('["likes lime", ', encoding="utf-8")
            r = skills.run_tool("remember", {"fact": "short voice"})
            self.assertIn("Error", r)
            self.assertEqual(skills.MEMORY_FILE.read_text(encoding="utf-8"), '["likes lime", ')

    def test_process_name_from_alias(self):
        self.assertEqual(skills._process_name("spotify:"), "spotify")
        self.assertEqual(skills._process_name("steam://open/main"), "steam")
        self.assertEqual(skills._process_name(r"C:\Games\Foo\Foo.exe"), "foo")
        self.assertEqual(skills._process_name("msedge"), "msedge")

    def test_close_app_empty_name_closes_nothing(self):
        with mock.patch.object(skills.subprocess, "run") as run:
            skills.close_app("  ")
            run.assert_not_called()

    @unittest.skipIf(skills.MAC, "Windows only")
    def test_start_does_not_use_cmd(self):
        with mock.patch.object(skills.os, "startfile", create=True) as sf, \
                mock.patch.object(skills.subprocess, "Popen") as popen:
            skills._start("https://example.com/?a=1&b=2")
            sf.assert_called_once_with("https://example.com/?a=1&b=2")
            popen.assert_not_called()

    def test_timer_needs_positive_time(self):
        with mock.patch.object(skills.threading, "Timer") as timer:
            skills.set_timer(0)
            timer.assert_not_called()

    def test_config_written_safely_and_broken_one_recovers(self):
        d = _setup.temp_dir()
        with mock.patch.object(core, "CONFIG", d / "config.json"):
            core.save_config({"brain": "opencode", "a": 1})
            core.save_config({"brain": "opencode", "a": 2})
            self.assertEqual(json.loads((d / "config.json.bak").read_text(encoding="utf-8"))["a"], 1)
            (d / "config.json").write_text('{"brain": "openc', encoding="utf-8")   # cut short
            self.assertEqual(core.load_config()["a"], 1)

    def test_unreadable_lock_file_is_not_replaced(self):
        d = _setup.temp_dir()
        (d / locks.FILE).write_text('{"locks": [{"app": "jarvis", "by": "Claude', encoding="utf-8")
        ok, other = locks.claim(d, "jarvis", "test")
        self.assertFalse(ok)
        self.assertIn("Claude", (d / locks.FILE).read_text(encoding="utf-8"))
        locks.release(d)
        self.assertIn("Claude", (d / locks.FILE).read_text(encoding="utf-8"))

    def test_deleting_one_file_outside_asks(self):
        asked = []
        w = watch.Watch([r"C:\AHK"], "Claude Pro", on_confirm=lambda q, folder=None: asked.append(q) or False,
                        cfg={"permission_mode": "always_ask"})
        self.assertFalse(w.command(r"Remove-Item C:\Users\me\Documents\notes.txt"))
        self.assertTrue(asked)
        self.assertTrue(w.command(r"Get-Content C:\AHK\HANDOFF.md"))


if __name__ == "__main__":
    unittest.main()
