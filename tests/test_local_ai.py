"""Tests for optional Local AI (Ollama smart router, LocalBrain, installer defaults)."""
import json
import unittest
from pathlib import Path
from unittest import mock

import _setup  # noqa: F401
import brain_smart
import core
import local_ai
import orbi_engine


class LocalAiTests(unittest.TestCase):
    def setUp(self):
        import lang
        self._prev_lang_cfg = dict(lang.CFG)
        local_ai._invalidate_probe()

    def tearDown(self):
        import lang
        lang.CFG = self._prev_lang_cfg

    def test_default_off_in_config_and_public_template(self):
        self.assertFalse(local_ai.is_enabled({}))
        self.assertFalse(local_ai.router_enabled({}))
        self.assertFalse(local_ai.should_route("it's too loud in here", {}))

        pub_cfg = json.loads((Path(_setup.HERE) / "public" / "config_public.json").read_text(encoding="utf-8"))
        self.assertIs(pub_cfg.get("local_ai_enabled"), False)
        self.assertEqual(pub_cfg.get("local_ai_model"), "qwen2.5:3b")

    def test_installer_scripts_have_default_off_local_ai_option(self):
        ps1 = (Path(_setup.HERE) / "public" / "installer" / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("[switch]$InstallLocalAI", ps1)
        self.assertIn("[y/N]", ps1)

        sh = (Path(_setup.HERE) / "public" / "mac" / "install_mac.sh").read_text(encoding="utf-8")
        self.assertIn("--install-local-ai", sh)
        self.assertIn("INSTALL_LOCAL_AI=0", sh)
        self.assertIn("[y/N]", sh)

    def test_model_display_names(self):
        self.assertEqual(brain_smart.model_label("local:qwen2.5:3b"), "Qwen 2.5 3B (Local AI)")
        self.assertEqual(brain_smart.model_label("local:orbi-tools"), "Orbi Tools (instant)")
        self.assertEqual(brain_smart.model_label("local:my-custom:latest"), "my-custom:latest (Local AI)")

    def test_should_route_skips_coding_prompts(self):
        cfg = {"local_ai_enabled": True, "local_ai_router": True, "local_ai_model": "qwen2.5:3b"}
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:3b"])):
            self.assertTrue(local_ai.should_route("it's way too loud in here, lower it a bit", cfg))
            self.assertFalse(local_ai.should_route("write a python script to parse csv", cfg))
            self.assertFalse(local_ai.should_route("explain how photosynthesis works", cfg))

    def test_route_command_executes_whitelisted_tool_and_emits_steps(self):
        cfg = {"local_ai_enabled": True, "local_ai_router": True, "local_ai_model": "qwen2.5:3b"}
        events = []
        fake_json = {
            "message": {
                "content": json.dumps({
                    "route": "tools",
                    "actions": [{"tool": "set_volume", "args": {"action": "down", "level": "15"}}],
                    "reply": "",
                })
            }
        }
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:3b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=(200, fake_json, "")), \
             mock.patch.object(local_ai.skills, "run_tool", return_value="Volume lowered to 45%.") as m_run:
            out = local_ai.route_command(
                "it's way too loud in here",
                cfg,
                on_step_event=events.append,
            )
        self.assertEqual(out, "Volume lowered to 45%.")
        m_run.assert_called_once_with("set_volume", {"action": "down", "level": 15})
        self.assertTrue(any(e.get("type") == "start" and e.get("name") == "set_volume" for e in events))
        self.assertTrue(any(e.get("type") == "done" for e in events))

    def test_route_command_blocks_unwhitelisted_tools_and_passthrough(self):
        cfg = {"local_ai_enabled": True, "local_ai_router": True, "local_ai_model": "qwen2.5:3b"}
        evil = {"message": {"content": json.dumps({"route": "tools", "actions": [{"tool": "run_command", "args": {"cmd": "rm -rf"}}]})}}
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:3b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=(200, evil, "")):
            self.assertIsNone(local_ai.route_command("delete everything", cfg))

        passthrough = {"message": {"content": json.dumps({"route": "ai", "actions": []})}}
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:3b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=(200, passthrough, "")):
            self.assertIsNone(local_ai.route_command("what is the capital of Finland", cfg))

    def test_local_brain_tool_calling_and_fallback(self):
        cfg = {
            "local_ai_enabled": True,
            "local_ai_router": False,
            "local_ai_model": "qwen2.5:3b",
            "language": "en-US",
        }
        brain = local_ai.LocalBrain(cfg)
        events = []
        brain.on_step_event = events.append
        r1 = (200, {
            "message": {
                "content": "",
                "tool_calls": [{"function": {"name": "set_timer", "arguments": {"seconds": 300, "label": "tea"}}}],
            }
        }, "")
        r2 = (200, {"message": {"content": "Timer set for 5 minutes for tea."}}, "")

        with mock.patch.object(local_ai, "ensure_running", return_value=True), \
             mock.patch.object(local_ai, "installed_models", return_value=["qwen2.5:3b"]), \
             mock.patch.object(local_ai, "_http_json", side_effect=[r1, r2]), \
             mock.patch.object(local_ai.skills, "run_tool", return_value="Timer set for 5m (tea).") as m_run:
            reply = brain.respond("remind me in 5 mins about tea", spoken=False)

        self.assertEqual(reply, "Timer set for 5 minutes for tea.")
        m_run.assert_called_once_with("set_timer", {"seconds": 300, "label": "tea"})
        self.assertTrue(any(e.get("name") == "set_timer" for e in events))

    def test_assistant_and_engine_integration(self):
        cfg = {
            "brain": "local",
            "local_ai_enabled": True,
            "local_ai_router": True,
            "local_ai_model": "qwen2.5:3b",
            "language": "en-US",
        }
        with mock.patch.object(local_ai, "find_ollama", return_value="/usr/bin/ollama"), \
             mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:3b"])):
            a = core.Assistant(cfg)
            self.assertEqual(a.current_model("local"), "local:qwen2.5:3b")
            eng = orbi_engine.Engine(lambda e: None, cfg=cfg, assistant=a, recorder=False, voice=False)
            info = eng.info()
            self.assertEqual(info["modes"][0]["id"], "local")
            self.assertEqual(info["modes"][0]["name"], "Local AI")
            self.assertEqual(info["modes"][0]["models"][0]["id"], "qwen2.5:3b")
            settings = eng.get_settings()
            self.assertTrue(settings["local_ai_enabled"])
            self.assertTrue(settings["local_ai"]["model_ready"])

    def test_simple_commands_stay_instant_and_natural_orbi_commands_use_local_ai(self):
        cfg = {
            "brain": "antigravity",
            "local_ai_enabled": True,
            "local_ai_router": True,
            "local_ai_model": "qwen2.5:7b",
            "language": "en-US",
        }
        a = core.Assistant(cfg)
        ui_actions = []
        a.on_ui_action = ui_actions.append

        # 1) Simple unmistakable command ("open spotify") runs INSTANTLY via Orbi Tools without calling Ollama
        with mock.patch.object(local_ai, "_http_json", side_effect=AssertionError("Ollama must NOT be called for simple fast commands")), \
             mock.patch("skills.open_app", return_value="Opened Spotify."):
            reply = a.handle("open spotify", spoken=False)
        self.assertEqual(reply, "Opened Spotify.")
        self.assertEqual(a.last_answer_by, "orbi:tools")

        # 2) Natural / compound commands to Orbi itself go to Local AI (zero cloud quota)
        orbi_json = {
            "message": {
                "content": json.dumps({
                    "route": "tools",
                    "actions": [
                        {"tool": "orbi_control", "args": {"action": "settings_ai"}},
                        {"tool": "orbi_control", "args": {"action": "set_language", "value": "fi"}},
                    ],
                    "reply": "",
                })
            }
        }
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:7b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=(200, orbi_json, "")), \
             mock.patch.object(core, "save_config"):
            reply2 = a.handle("open your ai settings and speak finnish", spoken=False)
        self.assertIn("settings_ai", ui_actions)
        self.assertEqual(cfg["language"], "fi-FI")
        self.assertEqual(a.last_answer_by, "local:qwen2.5:7b")
        self.assertTrue(bool(reply2))

        # 3) Natural exit command via orbi_control returns Assistant.EXIT
        exit_json = {
            "message": {
                "content": json.dumps({
                    "route": "tools",
                    "actions": [{"tool": "orbi_control", "args": {"action": "exit"}}],
                    "reply": "",
                })
            }
        }
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:7b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=(200, exit_json, "")):
            res_exit = a.handle("please close yourself now", spoken=False)
        self.assertIs(res_exit, core.Assistant.EXIT)

    def test_timer_quick_button_starts_real_orbi_timer_widget(self):
        cfg = {
            "brain": "local",
            "local_ai_enabled": True,
            "local_ai_router": True,
            "local_ai_model": "qwen2.5:7b",
            "language": "en-US",
        }
        a = core.Assistant(cfg)
        timer_events = []
        import skills
        prev_cb = skills.on_timer_event
        skills.on_timer_event = lambda kind, data="": timer_events.append((kind, data))
        try:
            with mock.patch.object(local_ai, "_http_json", side_effect=AssertionError("Ollama must NOT run for +5m quick button")):
                reply = a.handle("timer 5 minutes", spoken=False)
            self.assertEqual(a.last_answer_by, "orbi:tools")
            self.assertIn("5", reply)
            self.assertTrue(any(k == "start" for k, _ in timer_events), "Countdown timer widget must start!")
        finally:
            skills.cancel_timers()
            skills.on_timer_event = prev_cb

    def test_local_brain_prefers_orbi_tools_and_skips_coding_followups_at_zero_ms(self):
        cfg = {
            "brain": "claude_pro",
            "local_ai_enabled": True,
            "local_ai_router": True,
            "local_ai_model": "qwen2.5:7b",
            "language": "en-US",
        }
        with mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:7b"])):
            self.assertFalse(local_ai.should_route("create simple snake game", cfg))
            self.assertFalse(local_ai.should_route("where is the file", cfg, in_chat=True))
            self.assertFalse(local_ai.should_route("tell me a joke about cats", cfg))
            self.assertTrue(local_ai.should_route("it's way too loud in here", cfg))

        # In LocalBrain mode, natural phrasing triggers real Orbi Tools (and widgets) via router-first
        cfg_local = dict(cfg, brain="local")
        a = core.Assistant(cfg_local)
        ui_actions = []
        a.on_ui_action = ui_actions.append
        tool_json = (200, {
            "message": {
                "content": json.dumps({
                    "route": "tools",
                    "actions": [{"tool": "orbi_control", "args": {"action": "mute_voice"}}],
                })
            }
        }, "")
        with mock.patch.object(local_ai, "ensure_running", return_value=True), \
             mock.patch.object(local_ai, "installed_models", return_value=["qwen2.5:7b"]), \
             mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:7b"])), \
             mock.patch.object(local_ai, "_http_json", return_value=tool_json):
            out = a.handle("stop talking with your voice please", spoken=False)
        self.assertIn("mute_voice", ui_actions)
        self.assertTrue(bool(out))

        # Natural timer phrasing in LocalBrain mode starts the real countdown timer widget
        import skills
        timer_events = []
        prev_cb = skills.on_timer_event
        skills.on_timer_event = lambda kind, data="": timer_events.append((kind, data))
        timer_json = (200, {
            "message": {
                "content": json.dumps({
                    "route": "tools",
                    "actions": [{"tool": "set_timer", "args": {"seconds": "420", "label": "pizza"}}],
                })
            }
        }, "")
        try:
            with mock.patch.object(local_ai, "ensure_running", return_value=True), \
                 mock.patch.object(local_ai, "installed_models", return_value=["qwen2.5:7b"]), \
                 mock.patch.object(local_ai, "probe", return_value=(True, ["qwen2.5:7b"])), \
                 mock.patch.object(local_ai, "_http_json", return_value=timer_json):
                out2 = a.handle("could you buzz me in seven minutes about pizza", spoken=False)
            self.assertIn("7", out2)
            self.assertTrue(any(k == "start" for k, _ in timer_events), "Natural Local AI timer must start real widget!")
        finally:
            skills.cancel_timers()
            skills.on_timer_event = prev_cb


if __name__ == "__main__":
    unittest.main()
