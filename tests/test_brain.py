# Claude Pro brain: the auto log safety net and the system prompts (brain_claude_pro.py, brain_smart.py).
import unittest
import _setup  # noqa: F401

try:
    import brain_claude_pro as pro
    import brain_smart
except Exception as e:      # anthropic package missing (cloud)
    pro = None
    WHY = str(e)


@unittest.skipIf(pro is None, "brain modules can't load here")
class AutoLog(unittest.TestCase):
    def setUp(self):
        self.proj = _setup.temp_dir() / "AHK"
        (self.proj / "Toggler").mkdir(parents=True)
        self.handoff = self.proj / "HANDOFF.md"
        self.handoff.write_text("# HANDOFF\n\n## Log\n\n### old entry\nx\n", encoding="utf-8")
        self.changed = self.proj / "Toggler" / "app.py"
        self.changed.write_text("x", encoding="utf-8")

    def test_missing_entry_is_logged(self):
        pro.log_missing_handoff([self.proj], [str(self.changed)], "add a button", "Done.")
        h = self.handoff.read_text(encoding="utf-8")
        j = (self.proj / "ORBI_LOG.md").read_text(encoding="utf-8")
        self.assertIn("**Details:** ORBI_LOG.md", h)
        self.assertIn("UNTESTED", h)
        self.assertLess(h.index("auto log"), h.index("### old entry"))
        self.assertIn("**User asked:** add a button", j)

    def test_last_edit_line_updated(self):
        """HANDOFF.md line 1 "LAST EDIT: ..." (25 Nov) is replaced by the auto log; files without it stay as they are."""
        self.handoff.write_text("LAST EDIT: old\n# HANDOFF\n\n## Log\n\n### old entry\nx\n", encoding="utf-8")
        pro.log_missing_handoff([self.proj], [str(self.changed)], "add a button", "Done.")
        lines = self.handoff.read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines[0].startswith("LAST EDIT: 20"), lines[0])
        self.assertIn("Toggler", lines[0])
        self.assertEqual(lines[1], "# HANDOFF")
        import project_rules
        self.assertEqual(project_rules.set_last_edit("# HANDOFF\n", "LAST EDIT: x"), "# HANDOFF\n")

    def test_nothing_when_both_logs_written(self):
        before = self.handoff.read_text(encoding="utf-8")
        pro.log_missing_handoff([self.proj], [str(self.changed), str(self.handoff),
                                              str(self.proj / "ORBI_LOG.md")], "r", "r")
        pro.log_missing_handoff([self.proj], [str(self.proj / "ORBI_LOG.md")], "r", "r")
        self.assertEqual(self.handoff.read_text(encoding="utf-8"), before)


@unittest.skipIf(pro is None, "brain modules can't load here")
class Prompts(unittest.TestCase):
    def test_project_prompt_formats(self):
        text = pro.PROJECT_PROMPT.format(now="2026-11-24 09:00", folders="- C:\\AHK", locked="")
        for must in ("HANDOFF.md", "ORBI_LOG.md", "UNTESTED", "claim_app", "RESTARTS"):
            self.assertIn(must, text)

    def test_system_prompt_asks_for_voice_summary(self):
        text = brain_smart.build_system({}, "pro:default")
        self.assertIn("VOICE:", text)


class SavedMode(unittest.TestCase):
    def test_ai_choice_is_kept_for_next_start(self):
        import json
        from unittest import mock
        import core
        d = _setup.temp_dir()
        cfg = d / "config.json"
        for saved, expect in (("claude", "claude"), ("gemini", "gemini"), ("claude_pro", "claude_pro"), ("deepseek", "claude_pro"), (None, "claude_pro")):
            cfg.write_text(json.dumps({} if saved is None else {"brain": saved}), encoding="utf-8")
            with mock.patch.object(core, "CONFIG", cfg):
                self.assertEqual(core.load_config()["brain"], expect)
        cfg.write_text(json.dumps({"brain": "gemini", "gemini_model": "gemini-3.8-flash"}), encoding="utf-8")
        with mock.patch.object(core, "CONFIG", cfg):
            self.assertEqual(core.load_config()["gemini_model"], "gemini-3.8-flash")   # model choice kept too


class ShellOn(unittest.TestCase):
    """User, 24 Nov: Claude Pro and Antigravity get their own shell ("fully open"); Gemini (API) has none."""
    def test_claude_pro_gets_bash(self):
        from pathlib import Path
        from unittest import mock
        import brain_claude_pro as bcp
        b = bcp.ClaudeProBrain.__new__(bcp.ClaudeProBrain)
        b.exe, b.cfg, b.session_id, b.started, b.on_text = "claude", {}, "s", False, None
        with mock.patch.object(bcp, "project_folders", lambda cfg: []), mock.patch.object(bcp, "_supports", lambda e, f: True):
            cmd = b._command("default", "low", Path("s.txt"), Path("m.json"))
        self.assertIn("Bash", cmd[cmd.index("--tools") + 1].split(","))
        self.assertNotIn("--restricted", cmd)
        self.assertIn(bcp.SHELL_LINE, bcp.PROJECT_PROMPT)

    def test_gemini_says_it_has_no_shell(self):
        import brain_gemini
        text = brain_gemini.project_prompt({}, [])
        self.assertIn("There is no shell", text)
        self.assertNotIn("a shell (Bash)", text)


if __name__ == "__main__":
    unittest.main()
