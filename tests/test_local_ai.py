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
        local_ai._invalidate_probe()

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
        cfg = {"local_ai_enabled": True, "local_ai_model": "qwen2.5:3b", "language": "en-US"}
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


if __name__ == "__main__":
    unittest.main()
