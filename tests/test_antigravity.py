# Antigravity brain (brain_antigravity.py): runs `agy -p` like Claude Pro, Google sign-in.
# A fake agy process is used: nothing is installed or sent anywhere.
import io
import json
import unittest
from unittest import mock
import _setup  # noqa: F401

try:
    import brain_antigravity as ag
    import core
    import usage
except Exception as e:      # PC-only packages missing
    ag = None
    WHY = str(e)


class FakeProc:
    def __init__(self, events, code=0, err=""):
        self.stdout = io.StringIO("".join(json.dumps(e) + "\n" for e in events))
        self.stderr = io.StringIO(err)
        self.returncode = code

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        pass


def step(i, stype, **kw):
    return {"event": "step_update", "step_update": dict({"conversation_id": "c1", "step_index": i, "state": "DONE",
                                                         "step_type": stype}, **kw)}


GOOD = [{"event": "init", "conversation_id": "c1", "init": {"model": "gemini-4-hydrogen-medium"}},
        step(0, "user_input"),
        step(1, "agent_response", text_delta="Let me check."),
        step(2, "tool_call", tool_name="replace_file_content", file_path="C:/AHK/x.py"),
        step(3, "agent_response", text_delta="It is "),
        step(3, "agent_response", text_delta="noon."),
        {"event": "result", "result": {"conversation_id": "c1", "status": "SUCCESS", "response": "It is noon.",
                                       "usage": {"input_tokens": 9000, "output_tokens": 30, "thinking_tokens": 10}}}]
BUSY = [{"event": "init", "conversation_id": "c9", "init": {"model": "gemini-4-hydrogen-medium"}},
        step(0, "user_input"),
        {"event": "result", "result": {"status": "ERROR", "error": "No capacity available for model"}}]


@unittest.skipIf(ag is None, "brain modules can't load here")
class Antigravity(unittest.TestCase):
    def setUp(self):
        tmp = _setup.temp_dir()
        self.logged = []
        for p in (mock.patch.object(ag, "WORK", tmp / "antigravity"),
                  mock.patch.object(usage, "FILE", tmp / "usage.json"),
                  mock.patch.object(ag, "find_agy", lambda cfg=None: "agy.exe"),
                  mock.patch("brain_claude_pro.project_folders", lambda cfg: [tmp]),
                  mock.patch("brain_claude_pro.log_missing_handoff",
                             lambda roots, changed, req, rep: self.logged.append(changed))):
            p.start()
            self.addCleanup(p.stop)

    def run_brain(self, runs, cfg=None, text="what time is it"):
        b = ag.AntigravityBrain(cfg or {})
        live, calls = [], []
        b.on_text = lambda kind, t="": live.append((kind, t))

        def popen(cmd, **kw):
            calls.append((cmd, kw))
            return FakeProc(*runs.pop(0))
        with mock.patch.object(ag.subprocess, "Popen", popen):
            reply = b.respond(text, spoken=False)
        return b, reply, calls, live

    def test_answer_live_text_tools_and_usage(self):
        b, reply, calls, live = self.run_brain([(GOOD,)])
        self.assertEqual(reply, "It is noon.")
        self.assertEqual(live.count(("message", "")), 2)        # a new message after the tool call
        self.assertIn(("delta", "noon."), live)
        cmd, kw = calls[0]
        self.assertEqual(cmd[cmd.index("--model") + 1], "gemini-4-hydrogen-medium")
        settings = json.loads(cmd[cmd.index("--settings") + 1])
        # shell fully on (user, 24 Nov), but through Orbi's run_command (asks first, 26 Nov): agy's own is off
        self.assertIn("command(*)", settings["permissions"]["deny"])
        self.assertIn("mcp(orbi/*)", settings["permissions"]["allow"])
        import orbi_mcp
        self.assertIn("run_command", orbi_mcp.EXTRA)
        self.assertIn("--add-dir", cmd)
        self.assertNotIn("--conversation", cmd)
        self.assertEqual(kw["stdin"], ag.subprocess.DEVNULL)
        self.assertIn("Orbi", (ag.WORK / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("PROJECTS:", (ag.WORK / "AGENTS.md").read_text(encoding="utf-8"))
        rules = (ag.WORK / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("say so in one sentence at once", rules)     # no long workarounds
        self.assertIn("YOUR SHELL is Orbi's run_command tool", rules)
        mcp = json.loads((ag.WORK / ".agents" / "mcp_config.json").read_text(encoding="utf-8"))
        self.assertIn("serverUrl", mcp["mcpServers"]["orbi"])
        self.assertEqual(self.logged, [["C:/AHK/x.py"]])
        today = usage.antigravity_today()["gemini-4-hydrogen-medium"]
        self.assertEqual((today["answers"], today["input"], today["output"]), (1, 9000, 40))
        self.assertEqual(b.last_model, "ag:gemini-4-hydrogen-medium")
        # the next message continues the same conversation
        with mock.patch.object(ag.subprocess, "Popen", lambda cmd, **kw: calls.append((cmd, kw)) or FakeProc(GOOD)):
            b.respond("again", spoken=False)
        self.assertEqual(calls[-1][0][calls[-1][0].index("--conversation") + 1], "c1")

    def test_no_capacity_tries_the_next_good_model(self):
        b, reply, calls, _ = self.run_brain([(BUSY, 3), (GOOD,)])
        self.assertEqual(reply, "It is noon.")
        self.assertEqual(calls[1][0][calls[1][0].index("--model") + 1], "gemini-4-hydrogen-low")
        self.assertNotIn("--conversation", calls[1][0])          # the busy try's conversation is dropped
        self.assertIn("busy_at", usage.antigravity_today()["gemini-4-hydrogen-medium"])

    def test_all_busy_gives_a_clear_reason(self):
        with self.assertRaises(ag.AntigravityError) as cm:
            self.run_brain([(BUSY, 3), (BUSY, 3), (BUSY, 3)])
        with mock.patch.dict(core._cfg_cache, {"model_set": "free"}):        # Free models: "no free capacity"
            self.assertIn("no free capacity", core.error_reason("Antigravity", cm.exception))
        with mock.patch.dict(core._cfg_cache, {"model_set": "all"}):         # All models: servers overloaded
            self.assertIn("overloaded", core.error_reason("Antigravity", cm.exception))

    def test_shell_outside_the_project_warns_the_user(self):
        import watch
        events = GOOD[:3] + [step(2, "tool", tool_name="run_command",
                                  tool_info={"name": "run_command",
                                             "parameters": {"CommandLine": "Remove-Item C:\\Windows\\Temp\\x -Recurse"}})] + GOOD[4:]
        warns = []
        with mock.patch.object(watch, "LOG", _setup.temp_dir() / "w.txt"):
            b = ag.AntigravityBrain({})
            b.on_warn = warns.append
            shown = []
            b.on_step = shown.append
            with mock.patch.object(ag.subprocess, "Popen", lambda cmd, **kw: FakeProc(events)):
                b.respond("clean temp", spoken=False)
        self.assertEqual(len(warns), 1)
        self.assertIn("deletes files", warns[0])
        self.assertTrue("outside your trusted folders" in warns[0] or "outside your project folders" in warns[0])
        self.assertTrue(shown and ("Running" in shown[0] or "Ajan" in shown[0]))

    def test_busy_in_the_middle_moves_on_and_continues_the_work(self):
        err = step(5, "error_message", error="HTTP 503: No capacity available for model gemini-4-hydrogen-medium")
        mid = GOOD[:4] + [err, err, err] + GOOD[4:]
        shown = []
        b = ag.AntigravityBrain({})
        b.on_step = shown.append
        runs, calls = [(mid,), (GOOD,)], []
        with mock.patch.object(ag.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd) or FakeProc(*runs.pop(0))):
            reply = b.respond("make it better", spoken=False)
        self.assertEqual(reply, "It is noon.")
        self.assertEqual(calls[1][calls[1].index("--model") + 1], "gemini-4-hydrogen-low")   # not the same busy model
        self.assertEqual(calls[1][calls[1].index("--conversation") + 1], "c1")           # the work goes on
        self.assertIn("previous model was busy", calls[1][calls[1].index("-p") + 1])
        self.assertTrue(any("busy" in x for x in shown))

    def test_claim_app_without_task_works(self):
        import inspect
        self.assertEqual(inspect.signature(ag._claim_app).parameters["task"].default, "")

    def test_max_job_time_setting_and_timing_log(self):
        from brain_claude_pro import job_seconds
        self.assertEqual(job_seconds({}), 30 * 60)                      # default 30 min (user, 24 Nov)
        self.assertEqual(job_seconds({"max_job_minutes": 45}), 45 * 60)
        self.assertEqual(job_seconds({"max_job_minutes": "x"}), 30 * 60)
        b, reply, calls, _ = self.run_brain([(GOOD,)], cfg={"max_job_minutes": 15})
        cmd = calls[0][0]
        self.assertEqual(cmd[cmd.index("--print-timeout") + 1], "900s")
        log = (ag.WORK / "timing_log.txt").read_text(encoding="utf-8")
        self.assertIn("gemini-4-hydrogen-medium SUCCESS", log)
        self.assertIn("asked:", log)
        self.assertIn("never start a game", (ag.WORK / "AGENTS.md").read_text(encoding="utf-8"))

    def test_plain_chat_gets_short_project_rules_and_project_work_gets_full(self):
        self.run_brain([(GOOD,)], text="what is the capital of france")
        short = (ag.WORK / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("ordinary question or PC command", short)
        self.assertNotIn("ONE WORKER PER APP", short)
        self.run_brain([(GOOD,)], text="fix the bug in the snake game")
        full = (ag.WORK / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("ONE WORKER PER APP", full)
        self.assertNotIn("ordinary question or PC command", full)

    def test_only_strong_models_and_old_choice_falls_back(self):
        ids = [m[0] for m in ag.MODELS]
        self.assertFalse(any("gpt-oss" in m for m in ids))
        b = ag.AntigravityBrain({"antigravity_model": "gpt-oss-120b-medium"})
        self.assertEqual(b.model, ag.DEFAULT_MODEL)

    def test_free_models_have_gemini_4_hydrogen(self):
        # 26 Nov: Gemini 4 Hydrogen is on the free Antigravity plan and is the free default;
        # 3.8 Flash stays until it leaves (30 Nov) and then falls back to Hydrogen
        self.assertEqual(ag.DEFAULT_MODEL, "gemini-4-hydrogen-medium")
        free = [m[0] for m in ag.models_for_plan({"model_set": "free"})]
        for m in ("gemini-4-hydrogen-high", "gemini-4-hydrogen-medium", "gemini-4-hydrogen-low"):
            self.assertIn(m, free)
            self.assertIn(m, [x[0] for x in ag.MODELS])
        self.assertFalse(any("neon" in m or "carbon" in m or "argon" in m or "claude" in m for m in free))
        for flash in ("gemini-3.8-flash-high", "gemini-3.8-flash-medium", "gemini-3.8-flash-low"):
            self.assertTrue(ag.FALLBACK[flash][0].startswith("gemini-4-hydrogen"))
        for m in ag.FALLBACK:                       # every fallback is a real model
            self.assertTrue(all(x in [y[0] for y in ag.MODELS] for x in ag.FALLBACK[m]), m)

    def test_voice_switch_label_and_never_a_backup(self):
        import re
        self.assertTrue(re.search(core.ANTIGRAVITY_WORDS, "use antigravity"))
        self.assertTrue(re.search(core.ANTIGRAVITY_WORDS, "antigravity mode"))
        from brain_smart import build_system, model_label
        self.assertEqual(model_label("ag:gemini-3.8-flash-medium"), "Gemini 3.8 Flash (Antigravity)")
        self.assertIn("made by Google", build_system({}, "ag:gemini-3.8-flash-medium"))
        self.assertEqual(core.BACKUPS["antigravity"], ())
        self.assertIn("antigravity", core.LIVE_TEXT)


if __name__ == "__main__":
    unittest.main()
