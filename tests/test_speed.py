"""Tests for Orbi speed upgrades: fast_commands.py, memory deduplication, hands-free voice toggle,
and warm persistent CLI workers (Claude Pro + OpenCode)."""
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import _setup  # noqa: F401
import core
import fast_commands
import skills
import brain_claude_pro as bcp
import brain_opencode as boc


class FastCommandsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            "language": "en-US",
            "app_aliases": {"chrome": "chrome", "spotify": "spotify:", "notepad": "notepad"},
            "website_aliases": {"youtube": "https://www.youtube.com", "github": "https://github.com"},
            "usd_to_eur": 0.87,
        }
        import lang
        self._prev_lang = dict(lang.CFG)
        lang.CFG = self.cfg
        skills.CFG = self.cfg

    def tearDown(self):
        import lang
        lang.CFG = self._prev_lang

    def test_volume_and_media_shortcuts(self):
        with mock.patch.object(skills, "set_volume", return_value="Volume is 40 percent.") as sv:
            self.assertEqual(fast_commands.fast_command("set volume to 40%", self.cfg), "Volume is 40 percent.")
            sv.assert_called_with("set", 40)
            fast_commands.fast_command("äänenvoimakkuus 65", self.cfg)
            sv.assert_called_with("set", 65)
            fast_commands.fast_command("volume up 15", self.cfg)
            sv.assert_called_with("up", 15)
            fast_commands.fast_command("mute", self.cfg)
            sv.assert_called_with("mute")
        with mock.patch.object(skills, "media_control", return_value="OK") as mc:
            fast_commands.fast_command("pause music", self.cfg)
            mc.assert_called_with("play_pause")
            fast_commands.fast_command("next track", self.cfg)
            mc.assert_called_with("next")
            fast_commands.fast_command("edellinen kappale", self.cfg)
            mc.assert_called_with("previous")

    def test_timers_en_and_fi(self):
        with mock.patch.object(skills, "set_timer", return_value="Timer set.") as st:
            fast_commands.fast_command("set a timer for 5 minutes", self.cfg)
            st.assert_called_with(300, "")
            fast_commands.fast_command("timer 1h 30m for pasta", self.cfg)
            st.assert_called_with(5400, "pasta")
            fast_commands.fast_command("ajastin 45 sekuntia", self.cfg)
            st.assert_called_with(45, "")

    def test_apps_websites_search_folders_and_ui_actions(self):
        actions = []
        self.assertIn("settings", fast_commands.fast_command("open Orbi settings", self.cfg, ui_action=actions.append).lower())
        self.assertEqual(actions, ["settings"])
        self.assertIn("chats", fast_commands.fast_command("avaa keskustelut", self.cfg, ui_action=actions.append).lower())
        self.assertEqual(actions[-1], "chats")

        with mock.patch.object(skills, "open_app", return_value="Opened chrome.") as oa:
            fast_commands.fast_command("please open chrome", self.cfg)
            oa.assert_called_with("chrome")
            fast_commands.fast_command("avaa laskin", self.cfg)
            oa.assert_called_with("calculator")
            with mock.patch.object(skills, "_find_start_menu_shortcut", return_value=r"C:\Fake\Roblox.lnk"):
                fast_commands.fast_command("open roblox", self.cfg)
                oa.assert_called_with("roblox")

    def test_open_app_finds_uwp_store_apps_like_whatsapp(self):
        with mock.patch.object(skills, "_find_start_menu_shortcut", return_value=None), \
                mock.patch.object(skills, "_start_apps", return_value=[("WhatsApp", "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App")]), \
                mock.patch.object(skills.subprocess, "Popen") as popen:
            res = skills.open_app("whatsapp")
            self.assertIn("WhatsApp", res)
            popen.assert_called_once_with(["explorer.exe", r"shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"])
        with mock.patch.object(skills, "close_app", return_value="Closed.") as ca:
            fast_commands.fast_command("close spotify", self.cfg)
            ca.assert_called_with("spotify")
        with mock.patch.object(skills, "open_website", return_value="Opened site.") as ow:
            fast_commands.fast_command("open github", self.cfg)
            ow.assert_called_with("github")
            fast_commands.fast_command("go to yle.fi", self.cfg)
            ow.assert_called_with("yle.fi")
        with mock.patch.object(skills, "web_search_in_browser", return_value="Searched.") as ws:
            fast_commands.fast_command("google weather helsinki", self.cfg)
            ws.assert_called_with("weather helsinki")
        with mock.patch.object(skills, "play_on_youtube", return_value="YT.") as yt:
            fast_commands.fast_command("play lofi beats on youtube", self.cfg)
            yt.assert_called_with("lofi beats")
        with mock.patch.object(skills, "open_folder", return_value="Opened folder.") as of:
            fast_commands.fast_command("open downloads", self.cfg)
            of.assert_called_with("downloads")
            fast_commands.fast_command("avaa lataukset", self.cfg)
            of.assert_called_with("lataukset")

    def test_math_currency_units_and_random(self):
        self.assertIn("4 410", fast_commands.fast_command("what is 245 * 18", self.cfg))
        self.assertIn("36", fast_commands.fast_command("15% of 240", self.cfg))
        self.assertIn("87.00", fast_commands.fast_command("100 usd to eur", self.cfg))
        self.assertIn("62.1371", fast_commands.fast_command("100 km in miles", self.cfg))
        self.assertIn("0 c", fast_commands.fast_command("32 f to c", self.cfg))
        self.assertIsNotNone(fast_commands.fast_command("flip a coin", self.cfg))
        self.assertIsNotNone(fast_commands.fast_command("roll 2d6", self.cfg))
        self.assertIn(":", fast_commands.fast_command("what time is it", self.cfg))
        self.assertIsNotNone(fast_commands.fast_command("what date is it", self.cfg))
        self.assertIsNotNone(fast_commands.fast_command("paljonko kello on", self.cfg))

    def test_open_spotify_and_play_fast_path(self):
        with mock.patch.object(skills, "open_app", return_value="Opened spotify.") as oa, \
             mock.patch.object(skills, "media_control", return_value="Media play/pause.") as mc, \
             mock.patch("time.sleep"):
            out = fast_commands.fast_command("open Spotify and start playing random song", self.cfg)
        self.assertIn("Opened spotify.", out)
        self.assertIn("Media play/pause.", out)
        oa.assert_called_with("spotify")
        mc.assert_called_with("play_pause")

    def test_window_control_fast_path(self):
        with mock.patch.object(skills, "window_action", return_value="Minimized chrome.") as wa:
            self.assertEqual(fast_commands.fast_command("minimize chrome", self.cfg), "Minimized chrome.")
            wa.assert_called_with("minimize", "chrome")
            fast_commands.fast_command("focus spotify", self.cfg)
            wa.assert_called_with("focus", "spotify")
            fast_commands.fast_command("maximize notepad", self.cfg)
            wa.assert_called_with("maximize", "notepad")
            # not an app / ambiguous: still the AI's job
            self.assertIsNone(fast_commands.fast_command("restore the backup", self.cfg))
            # "minimize all windows" stays the show-desktop shortcut, not a window call
            self.assertIsNotNone(fast_commands.fast_command("minimize all windows", self.cfg))
            wa.assert_called_with("maximize", "notepad")

    def test_open_browser_and_search_in_one_local_step(self):
        with mock.patch.object(skills, "open_app", return_value="Opened chrome.") as oa, \
             mock.patch.object(skills, "web_search_in_browser", return_value="Searched.") as ws, \
             mock.patch("time.sleep"):
            out = fast_commands.fast_command("open chrome and search for best laptops", self.cfg)
        self.assertIn("Opened chrome.", out)
        self.assertIn("Searched.", out)
        oa.assert_called_with("chrome")
        ws.assert_called_with("best laptops")

    def test_run_local_commands_runs_several_in_one_call(self):
        with mock.patch.object(skills, "set_volume", return_value="Volume 40."), \
             mock.patch.object(skills, "media_control", return_value="Paused."), \
             mock.patch.object(skills, "open_app", return_value="Opened chrome."):
            out = skills.run_local_commands(["set volume to 40", "pause music", "open chrome"])
        self.assertEqual(out.splitlines(), ["Volume 40.", "Paused.", "Opened chrome."])
        self.assertIn("Not a local Orbi command", skills.run_local_commands(["write me a poem"]))

    def test_project_rules_are_skipped_for_plain_chat(self):
        import project_rules
        folders = ["C:\\Users\\timih\\OneDrive\\Desktop\\AHK"]
        self.assertFalse(project_rules.needs_project_rules("what is the capital of france", folders))
        self.assertTrue(project_rules.needs_project_rules("fix the bug in the snake game", folders))
        self.assertTrue(project_rules.needs_project_rules("continue", folders))
        self.assertLess(len(project_rules.PROJECT_PROMPT_SHORT), len(project_rules.PROJECT_PROMPT) / 3)

    def test_api_history_is_trimmed_to_budget(self):
        from brain_smart import SmartBrain
        b = SmartBrain.__new__(SmartBrain)
        b.cfg = {"history_max_chars": 2000}
        b.messages = []
        for i in range(20):
            b.messages.append({"role": "user", "content": f"question {i} " + "x" * 200})
            b.messages.append({"role": "assistant", "content": [{"type": "text", "text": "y" * 200}]})
        b._trim_history()
        self.assertLessEqual(sum(len(json.dumps(m)) for m in b.messages), 2000)
        self.assertEqual(b.messages[0]["role"], "user")
        self.assertIn("question 19", b.messages[-2]["content"])

    def test_mcp_server_is_marked_always_load(self):
        import orbi_mcp
        self.assertTrue(orbi_mcp.start(always_load=True)["mcpServers"]["orbi"]["alwaysLoad"])
        self.assertNotIn("alwaysLoad", orbi_mcp.start(always_load=False)["mcpServers"]["orbi"])

    def test_fallback_preserves_voice_summary_line(self):
        import voice
        asst = core.Assistant({"brain": "opencode", "opencode_model": "opencode/nemotron-3.5-super-vl-free",
                               "fallback_model": "opencode:opencode/deepseek-v4.1-flash-free"})
        b_fail = mock.MagicMock()
        b_fail.respond.side_effect = RuntimeError("OpenCode is overloaded")
        b_ok = mock.MagicMock()
        b_ok.last_model = "opencode:opencode/deepseek-v4.1-flash-free"
        b_ok.respond.return_value = "VOICE: Spotify is open.\nOpened Spotify and hit play."
        with mock.patch.object(asst, "brain", side_effect=[b_fail, b_fail, b_ok]), \
             mock.patch.object(core, "has_key", return_value=True), \
             mock.patch.object(core, "is_transient_busy", return_value=False):
            reply = asst.handle("open Spotify and play X", spoken=True)
        clean, summary = voice.split_summary(reply)
        self.assertEqual(summary, "Spotify is open.")
        self.assertNotIn("VOICE:", clean)
        self.assertIn("fallback DeepSeek", clean)

    def test_conversational_and_coding_prompts_go_to_ai(self):
        for prompt in (
            "can u open this Orbi apps settings using Windos UI",
            "how do I open chrome in python?",
            "why is my volume so quiet when playing games",
            "write a script to close spotify when idle",
            "make a scan",
            "close orbi",
        ):
            self.assertIsNone(fast_commands.fast_command(prompt, self.cfg), f"should not fast-path: {prompt}")

    def test_remember_deduplicates(self):
        tmp = _setup.temp_dir() / "mem.json"
        with mock.patch.object(skills, "MEMORY_FILE", tmp), mock.patch.object(skills, "_share_memory"):
            skills.remember("Keep replies short.")
            skills.remember("keep   replies   short.")
            saved = json.loads(tmp.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)


class HandsFreeAndWarmTest(unittest.TestCase):
    def test_handsfree_switch_updates_review_speech(self):
        from PySide6.QtWidgets import QApplication, QWidget
        from ui_settings import SettingsDialog
        global _QT_APP
        _QT_APP = QApplication.instance() or QApplication([])

        class FakeWin(QWidget):
            def __init__(self):
                super().__init__()
                self.cfg = {"review_speech": True, "language": "en-US", "project_folders": []}
                self.voice = mock.MagicMock()

            def _set_startup(self, *a): pass
            def _set_reopen_last(self, *a): pass
            def _set_pause_key(self, *a): pass
            def _set_wake_word(self, *a): pass

        win = FakeWin()
        with mock.patch("ui_settings.save_config") as save, mock.patch("startup.enabled", return_value=False):
            dlg = SettingsDialog(win)
            self.assertFalse(dlg.handsfree_sw.isChecked())
            dlg.handsfree_sw.setChecked(True)
            self.assertFalse(win.cfg["review_speech"])
            save.assert_called()
            dlg.handsfree_sw.setChecked(False)
            self.assertTrue(win.cfg["review_speech"])
            dlg.close()
            dlg.deleteLater()
        win.close()
        win.deleteLater()
        QApplication.processEvents()

    def test_claude_pro_persistent_worker_reused_across_turns(self):
        class FakePersistentProc:
            def __init__(self):
                self.pid = 4242
                self.returncode = None
                self.written = []
                self._turn = 0
                self.stderr = io.StringIO("")
                self.stdin = self
                self.closed = False
                self.stdout = self._iter_out()

            def poll(self):
                return self.returncode

            def write(self, s):
                self.written.append(s)

            def flush(self):
                pass

            def close(self):
                self.closed = True

            def kill(self):
                self.returncode = -9

            def _iter_out(self):
                for i in (1, 2):
                    yield json.dumps({"type": "system", "subtype": "init", "model": "claude-haiku-5-5"}) + "\n"
                    yield json.dumps({"type": "result", "result": f"Reply {i}", "usage": {}}) + "\n"

        fake = FakePersistentProc()
        popens = []
        b = bcp.ClaudeProBrain({"claude_pro_model": "claude-haiku-5-5", "warm_cli": True})
        with mock.patch.object(bcp, "_supports", return_value=True), \
             mock.patch.object(bcp, "project_folders", return_value=[]), \
             mock.patch.object(bcp.subprocess, "Popen", lambda *a, **kw: popens.append(a[0]) or fake), \
             mock.patch.object(bcp.orbi_mcp, "start", return_value={"mcpServers": {"orbi": {"url": "http://127.0.0.1:1/mcp", "headers": {}}}}), \
             mock.patch.object(bcp.usage, "record_pro"), \
             mock.patch.object(b, "_kill_proc", lambda p: p.kill()):
            r1 = b.respond("hello 1", spoken=False)
            r2 = b.respond("hello 2", spoken=False)
            self.assertEqual(r1, "Reply 1")
            self.assertEqual(r2, "Reply 2")
            self.assertEqual(len(popens), 1)                  # spawned ONCE, reused for turn 2!
            self.assertIn("--input-format", popens[0])
            self.assertEqual(len(fake.written), 2)
            b.close()
        self.assertIsNone(b._warm_proc)

    def test_opencode_in_live_text(self):
        self.assertIn("opencode", core.LIVE_TEXT)


if __name__ == "__main__":
    unittest.main()
