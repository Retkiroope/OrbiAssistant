# orbi_shell.py: Orbi asks BEFORE an AI's command runs (user, 26 Nov), then the AI continues with the answer
import json
import os
import unittest
from unittest import mock
import _setup  # noqa: F401
import orbi_shell
import watch

ROOTS = [r"C:\Users\timih\OneDrive\Desktop\AHK"]


class OrbiShell(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(watch, "LOG", _setup.temp_dir() / "watch_log.txt")
        p.start()
        self.addCleanup(p.stop)
        watch.reset_session_approvals()
        self.asked = []
        self.answer = (True, False)
        self.cfg = {"permission_mode": "ask_once"}
        self.w = watch.Watch(ROOTS, "Antigravity", on_confirm=self._confirm, cfg=self.cfg)
        orbi_shell.WATCH = self.w
        self.addCleanup(setattr, orbi_shell, "WATCH", None)

    def _confirm(self, q, folder=None, always=False):
        self.asked.append((q, folder, always))
        return self.answer

    def test_denied_command_never_runs(self):
        self.answer = (False, False)
        with mock.patch.object(orbi_shell.subprocess, "Popen") as popen:
            out = orbi_shell.run_command(r"Get-ChildItem C:\Users\timih\Documents")
        popen.assert_not_called()
        self.assertTrue(out.startswith("DENIED"))
        self.assertEqual(len(self.asked), 1)

    @unittest.skipUnless(os.name == "nt", "PowerShell")
    def test_allowed_command_runs_and_returns_output(self):
        out = orbi_shell.run_command("Write-Output 'hello from orbi'")
        self.assertIn("exit code 0", out)
        self.assertIn("hello from orbi", out)
        self.assertEqual(self.asked, [])            # inside the trusted folders: no question
        self.assertFalse(orbi_shell.busy())

    @unittest.skipUnless(os.name == "nt", "PowerShell")
    def test_multiline_powershell_block_returns_output(self):
        # 26 Nov bug: `-Command -` over stdin silently dropped multi-line try/catch blocks with exit code 0
        cmd = "try {\n\n    Write-Output 'MULTILINE-OK'\n} catch {\n    Write-Output 'ERR'\n}"
        out = orbi_shell.run_command(cmd)
        self.assertIn("exit code 0", out)
        self.assertIn("MULTILINE-OK", out)

    def test_never_mode_blocks_without_asking(self):
        self.cfg["permission_mode"] = "never"
        self.assertTrue(orbi_shell.run_command(r"dir C:\Users\timih\Documents").startswith("DENIED"))
        self.assertEqual(self.asked, [])

    def test_always_allow_is_saved_for_crucial_actions(self):
        self.answer = (True, True)                  # "Always allow"
        with mock.patch("core.save_config") as save:
            self.assertTrue(self.w.command("shutdown /r /t 0"))
        save.assert_called_once()
        self.assertTrue(self.asked[0][2])           # the popup offered "Always allow"
        self.assertIn("restart or shut down the PC", self.cfg["always_allow"])
        watch.reset_session_approvals()
        self.cfg["permission_mode"] = "always_ask"
        self.assertTrue(self.w.command("shutdown /s"))
        self.assertEqual(len(self.asked), 1)        # saved: not asked again

    def test_claude_permission_prompt_answers(self):
        allow = json.loads(orbi_shell.approve_action("Bash", {"command": "git status"}))
        self.assertEqual(allow, {"behavior": "allow", "updatedInput": {"command": "git status"}})
        self.answer = (False, False)
        deny = json.loads(orbi_shell.approve_action("Write", {"file_path": r"C:\Users\timih\Documents\a.txt",
                                                               "content": "x"}))
        self.assertEqual(deny["behavior"], "deny")
        self.assertIn("DENIED", deny["message"])

    def test_own_shells_when_always_allowed(self):
        # user, 26 Nov: Antigravity / OpenCode use their own shells when Settings says "Always allow"
        import agy_steps
        import brain_opencode
        import edition
        cfg = {"permission_mode": "dont_ask"}
        with mock.patch.object(edition, "CFG", cfg):
            self.assertEqual(orbi_shell.mode(cfg), "native")
            s = json.loads(agy_steps.settings_json(cfg))["permissions"]
            self.assertIn("command(*)", s["allow"])
            self.assertNotIn("deny", s)
            oc = json.loads(brain_opencode.run_env("m")["OPENCODE_CONFIG_CONTENT"])
            # own shell on; only OpenCode's blocking `question` tool stays off (headless Orbi, run_env)
            self.assertEqual(oc.get("permission"), {"question": "deny"})
            cfg["permission_mode"] = "ask_once"
            self.assertEqual(orbi_shell.mode(cfg), "orbi")
            self.assertIn("command(*)", json.loads(agy_steps.settings_json(cfg))["permissions"]["deny"])
            oc = json.loads(brain_opencode.run_env("m")["OPENCODE_CONFIG_CONTENT"])
            self.assertEqual(oc["permission"]["bash"], "deny")

    def test_register_only_with_shell_on(self):
        extra = {}
        orbi_shell.register(extra, False)
        self.assertNotIn("run_command", extra)
        orbi_shell.register(extra, True)
        self.assertIn("run_command", extra)


if __name__ == "__main__":
    unittest.main()
