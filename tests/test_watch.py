# watch.py: tells the user when Claude Pro / Antigravity do something sketchy or work outside the project folders
# (their shell is fully on, user 24 Nov). Warns; asks before outside folders / crucial actions (permission setting).
import unittest
from unittest import mock
import _setup  # noqa: F401
import watch

ROOTS = [r"C:\Users\timih\OneDrive\Desktop\AHK"]


class Watch(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(watch, "LOG", _setup.temp_dir() / "watch_log.txt")
        p.start()
        self.addCleanup(p.stop)
        self.got = []
        self.w = watch.Watch(ROOTS, "Antigravity", self.got.append)

    def test_normal_work_is_quiet(self):
        self.w.command(r'python -m unittest discover -s C:\Users\timih\OneDrive\Desktop\AHK\jarvis\tests')
        self.w.command("git status")
        self.w.path(r"C:\Users\timih\OneDrive\Desktop\AHK\jarvis\app.py", True)
        self.assertEqual(self.got, [])

    def test_risky_commands_warn(self):
        for cmd in ("Remove-Item -Recurse -Force build", "reg add HKCU\\Software\\X /v a /d 1", "shutdown /s /t 0",
                    "Invoke-WebRequest https://x.example/a.exe -OutFile a.exe", "winget install foo",
                    "Stop-Process -Name chrome", "schtasks /create /tn x /tr y"):
            self.w.command(cmd)
        self.assertEqual(len(self.got), 7)
        self.assertIn("deletes files", self.got[0])
        self.assertIn("registry", self.got[1])

    def test_outside_the_project_folders_warns(self):
        self.w.command(r'type C:\Users\timih\Documents\notes.txt')
        self.w.path(r"C:\Windows\System32\drivers\etc\hosts", True)
        self.w.path(r"C:\Users\timih\OneDrive\Desktop\AHK\Hack\x.py", False)
        self.w.path(r"C:\Users\timih\OneDrive\Desktop\AHK\jarvis\.env", False)
        self.assertEqual(len(self.got), 4)
        self.assertTrue("outside your trusted folders" in self.got[0] or "outside your project folders" in self.got[0])
        self.assertIn("changed a file outside", self.got[1])
        self.assertIn("Hack", self.got[2])
        self.assertIn("key / password", self.got[3])

    def test_same_warning_once_and_logged(self):
        self.w.command("shutdown /r")
        self.w.command("shutdown /r")
        self.assertEqual(len(self.got), 1)
        self.assertIn("shutdown", watch.LOG.read_text(encoding="utf-8"))

    def test_permission_ask_once_and_session_cache(self):
        watch.reset_session_approvals()
        prompts = []
        def fake_confirm(q, folder=None):
            prompts.append((q, folder))
            return True, False

        w = watch.Watch(ROOTS, "Antigravity", on_confirm=fake_confirm, cfg={"permission_mode": "ask_once"})
        # 1st call outside folder
        res1 = w.path(r"C:\Users\timih\Documents\test.txt", writing=True)
        self.assertTrue(res1)
        self.assertEqual(len(prompts), 1)

        # 2nd call to same folder in same chat -> should be cached, no new prompt
        res2 = w.path(r"C:\Users\timih\Documents\other.txt", writing=True)
        self.assertTrue(res2)
        self.assertEqual(len(prompts), 1)

    def test_permission_always_ask(self):
        watch.reset_session_approvals()
        prompts = []
        def fake_confirm(q, folder=None):
            prompts.append((q, folder))
            return True, False

        w = watch.Watch(ROOTS, "Antigravity", on_confirm=fake_confirm, cfg={"permission_mode": "always_ask"})
        w.path(r"C:\Users\timih\Documents\test.txt", writing=True)
        w.path(r"C:\Users\timih\Documents\other.txt", writing=True)
        self.assertEqual(len(prompts), 2)

    def test_permission_dont_ask(self):
        watch.reset_session_approvals()
        prompts = []
        def fake_confirm(q, folder=None):
            prompts.append((q, folder))
            return True, False

        w = watch.Watch(ROOTS, "Antigravity", on_confirm=fake_confirm, cfg={"permission_mode": "dont_ask"})
        res = w.path(r"C:\Users\timih\Documents\test.txt", writing=True)
        self.assertTrue(res)
        self.assertEqual(len(prompts), 0)

    def test_command_outside_asks_once_per_folder(self):
        # 26 Nov: Antigravity's commands outside trusted folders only warned, even with "Ask once per folder"
        watch.reset_session_approvals()
        asked = []
        w = watch.Watch(ROOTS, "Antigravity", on_confirm=lambda q, folder=None: asked.append(folder) or (True, False),
                        cfg={"permission_mode": "ask_once"})
        self.assertTrue(w.command(r'type C:\Users\timih\Documents\notes.txt'))
        self.assertTrue(w.command(r'type C:\Users\timih\Documents\other.txt'))
        self.assertEqual(asked, [r"C:\Users\timih\Documents"])
        self.assertTrue(w.command(r'type "C:\Some Folder\With Space\a.txt"'))
        self.assertEqual(asked[-1], r"C:\Some Folder\With Space")

    def test_command_outside_denied_blocks(self):
        watch.reset_session_approvals()
        w = watch.Watch(ROOTS, "OpenCode", on_confirm=lambda q, folder=None: (False, False),
                        cfg={"permission_mode": "ask_once"})
        self.assertFalse(w.command(r'Get-ChildItem C:\Users\timih\Documents'))
        self.assertFalse(w.workdir(r"C:\Users\timih\Documents"))
        self.assertTrue(w.workdir(r"C:\Users\timih\OneDrive\Desktop\AHK\orbi"))

    def test_running_an_installed_program_is_not_outside(self):
        # running Python / AutoHotkey from where they are installed isn't working in that folder
        watch.reset_session_approvals()
        asked = []
        w = watch.Watch(ROOTS, "Antigravity", self.got.append,
                        on_confirm=lambda q, folder=None: asked.append(folder) or (True, False),
                        cfg={"permission_mode": "ask_once"})
        home = str(watch.Path.home())
        w.command(home + r'\AppData\Local\Programs\Python\Python311\python.exe -c "import ctypes"')
        w.command(r'& "C:\Program Files\AutoHotkey\v2\AutoHotkey64.exe" C:\Users\timih\OneDrive\Desktop\AHK\x.ahk')
        self.assertEqual(asked, [])
        self.assertEqual(self.got, [])

    def test_urls_are_not_paths(self):
        self.assertEqual(watch._paths("curl https://a.com/c/d"), [])

    def test_permission_blocked_returns_false(self):
        watch.reset_session_approvals()
        def fake_deny(q, folder=None):
            return False, False

        w = watch.Watch(ROOTS, "Antigravity", on_confirm=fake_deny, cfg={"permission_mode": "ask_once"})
        res = w.path(r"C:\Users\timih\Documents\test.txt", writing=True)
        self.assertFalse(res)

    def test_long_risky_command_includes_matched_trigger_and_full_command(self):
        long_cmd = "powershell -Command \"\n" + ("$x = 'a' * 10\n" * 20) + "Invoke-Expression $x\n\""
        self.w.command(long_cmd, ask=False)
        self.assertEqual(len(self.got), 1)
        self.assertIn("matched: Invoke-Expression", self.got[0])
        self.assertIn("…", self.got[0])
        self.assertIn(watch.DETAILS_SEP, self.got[0])
        self.assertIn("Invoke-Expression $x", self.got[0].split(watch.DETAILS_SEP, 1)[1])

    def test_warn_card_and_confirm_dialog_show_full_command_and_fit(self):
        import ui_widgets
        import ui_dialogs
        from PySide6.QtWidgets import QApplication, QPlainTextEdit
        global _QT_APP
        _QT_APP = QApplication.instance() or QApplication([])
        chat = ui_widgets.Chat()
        chat.resize(520, 400)
        chat.show()
        QApplication.processEvents()
        long_cmd = "powershell -Command " + ("A" * 200) + "\nInvoke-Expression $code"
        chat.add("warn", "⚠ Antigravity ran a risky command (matched: Invoke-Expression): preview…"
                 + watch.DETAILS_SEP + long_cmd, save=False)
        QApplication.processEvents()
        edits = chat.findChildren(QPlainTextEdit)
        self.assertEqual(len(edits), 1)
        self.assertIn("Invoke-Expression $code", edits[0].toPlainText())
        self.assertLessEqual(chat.bubbles[-1][0].maximumWidth(), 520)
        chat.close()
        chat.deleteLater()

        dlg = ui_dialogs.Confirm(None, "Antigravity wants to run a command: preview…" + watch.DETAILS_SEP + long_cmd,
                                 folder=r"C:\Users\timih\Documents", can_always=True)
        dlg_edits = dlg.findChildren(QPlainTextEdit)
        self.assertEqual(len(dlg_edits), 1)
        self.assertIn("Invoke-Expression $code", dlg_edits[0].toPlainText())
        self.assertLessEqual(dlg.width(), 620)
        dlg.close()
        dlg.deleteLater()
        QApplication.processEvents()


if __name__ == "__main__":
    unittest.main()
