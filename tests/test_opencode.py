import json
import tempfile
from pathlib import Path
import unittest
from unittest import mock
import _setup  # noqa: F401

import core
import brain_opencode


class TestOpenCode(unittest.TestCase):
    def test_find_opencode(self):
        found = brain_opencode.find_opencode({})
        self.assertIsNotNone(found)

    def test_auth_status(self):
        ok, msg = brain_opencode.auth_status({})
        self.assertTrue(ok)
        self.assertIn("OpenCode", msg)

    def test_brain_init_and_reset(self):
        brain = brain_opencode.OpenCodeBrain({"opencode_model": "opencode/deepseek-v4.1-flash-free"})
        self.assertEqual(brain.current_model(), "opencode/deepseek-v4.1-flash-free")
        brain.session_id = "test-session"
        brain.reset()
        self.assertIsNone(brain.session_id)

    def test_core_mode_and_model(self):
        asst = core.Assistant({"brain": "opencode", "opencode_model": "opencode/deepseek-v4.1-flash-free"})
        self.assertEqual(asst.mode, "opencode")
        self.assertEqual(asst.current_model(), "opencode:opencode/deepseek-v4.1-flash-free")

    def test_multiline_prompt_keeps_the_model(self):
        """24 Nov: opencode.cmd (cmd.exe) cut the args at the first line break, --model was lost and OpenCode used
        OpenAI with the PC's key. Options now come first, and through a .cmd the prompt is one line."""
        brain = brain_opencode.OpenCodeBrain({})
        with mock.patch.object(brain_opencode, "find_opencode", return_value=r"C:\npm\opencode.cmd"):
            cmd = brain._command('rules:\nline 2 "x" 50%\n\nsay hi', "opencode/deepseek-v4.1-flash-free", [])
        self.assertEqual(cmd[1:4], ["run", "--model", "opencode/deepseek-v4.1-flash-free"])
        self.assertNotIn("\n", cmd[-1])
        self.assertNotIn("%", cmd[-1])
        self.assertNotIn('"', cmd[-1])

    def test_no_paid_keys_and_free_default_model(self):
        import json
        with mock.patch.dict(brain_opencode.os.environ, {"OPENAI_API_KEY": "sk-x", "ANTHROPIC_API_KEY": "y"}):
            env = brain_opencode.run_env("opencode/nemotron-3.5-super-vl-free")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertEqual(json.loads(env["OPENCODE_CONFIG_CONTENT"])["model"], "opencode/nemotron-3.5-super-vl-free")

    def test_error_never_says_key_or_paid(self):
        why = core.error_reason("OpenCode", RuntimeError("Error: Incorrect API key provided"))
        self.assertNotIn("API key was rejected", why)

    def test_free_usage_limit_detected_fast_and_clear(self):
        line = 'timestamp=2026-11-24T18:02:24.983Z level=ERROR message="stream error" error.error="AI_APICallError: Free usage limit reached. Subscribe to OpenCode Go"'
        fatal = brain_opencode._extract_fatal_error(line)
        self.assertIsNotNone(fatal)
        self.assertIn("Free usage limit reached", fatal)
        why = core.error_reason("OpenCode", brain_opencode.OpenCodeError(fatal))
        self.assertIn("free limit", why.lower())
        self.assertNotIn("can't be reached", why.lower())

    def test_tool_event_parsed(self):
        """25 Nov: OpenCode 1.19 sends part.tool + part.state.input; Jarvis read tool_name/parameters and saw nothing."""
        part = {"type": "tool", "tool": "write",
                "state": {"status": "completed", "input": {"filePath": r"C:\x\a.txt", "content": "hi"}}}
        name, params = brain_opencode.tool_call(part)
        self.assertEqual(name, "write")
        self.assertEqual(params["path"], r"C:\x\a.txt")
        self.assertEqual(brain_opencode.tool_call({"tool_name": "bash", "parameters": {"command": "dir"}}),
                         ("bash", {"command": "dir"}))

    def test_jarvis_tools_and_rules_given(self):
        """25 Nov: OpenCode had no Jarvis PC tools and no rules, so models only talked."""
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(brain_opencode, "RULES_FILE", Path(tmp) / "rules.md"), \
                mock.patch.object(brain_opencode.orbi_mcp, "start", return_value={"mcpServers": {"orbi": {
                    "type": "http", "url": "http://127.0.0.1:1/mcp", "headers": {"Authorization": "Bearer t"}}}}):
            extra = brain_opencode.jarvis_config({}, "opencode/nemotron-3.5-lightning-free")
            rules = (Path(tmp) / "rules.md").read_text(encoding="utf-8")
            env = brain_opencode.run_env("opencode/nemotron-3.5-lightning-free", extra)
        oc = json.loads(env["OPENCODE_CONFIG_CONTENT"])
        self.assertEqual(oc["mcp"]["orbi"]["type"], "remote")
        self.assertEqual(oc["mcp"]["orbi"]["headers"]["Authorization"], "Bearer t")
        self.assertEqual(oc["model"], "opencode/nemotron-3.5-lightning-free")
        self.assertIn("NVIDIA", rules)
        self.assertIn("orbi_", rules)

    def test_big_job_silence_is_not_killed(self):
        """25 Nov: "make a golf game" was killed after 60 s of silence while the model wrote a big file, and the
        user saw "OpenCode can't be reached"."""
        v = brain_opencode.watch_verdict
        began = 1000.0
        state = {"progress": True, "last_event": began + 5, "step": "Writing game.py", "step_at": began + 5}
        self.assertIsNone(v(state, began + 5 + 170, began, 3600))      # 170 s of silence mid-job: keep going
        self.assertIsNone(v(state, began + 5 + 400, began, 3600))      # one long file write: keep going
        self.assertEqual(v(state, began + 5 + 601, began, 3600), "stalled")
        self.assertEqual(v(state, began + 300, began, 240), "limit")   # Settings > max time per job still wins
        self.assertEqual(v({"progress": False, "last_event": began}, began + 181, began, 3600), "silent")
        self.assertIsNone(v({"progress": False, "last_event": began}, began + 100, began, 3600))

    def test_stop_message_is_clear_not_cant_be_reached(self):
        for verdict in ("stalled", "step", "limit"):
            why = core.error_reason("OpenCode", brain_opencode.OpenCodeError(brain_opencode.stop_text(verdict, 1800)))
            self.assertNotIn("can't be reached", why)
            self.assertIn("OpenCode stopped", why)
        self.assertIn("30 min", brain_opencode.stop_text("limit", 1800))

    def test_voice_switch_opencode(self):
        asst = core.Assistant({"brain": "claude_pro"})
        with mock.patch.object(core, "save_config"):      # never write the real config.json (24 Nov: it wiped it)
            reply = asst.handle("käytä opencodea", spoken=True)
        self.assertEqual(asst.mode, "opencode")


if __name__ == "__main__":
    unittest.main()
