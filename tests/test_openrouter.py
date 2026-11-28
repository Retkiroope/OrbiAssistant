# OpenRouter brain (brain_openrouter.py): OpenRouter's free auto-router, Orbi's PC tools by tool calling. No network used.
import io
import json
import unittest
import urllib.error
from unittest import mock
import _setup  # noqa: F401

try:
    import brain_openrouter as o
    import core
except Exception as e:      # PC-only packages missing
    o = None
    WHY = str(e)


def answer(text, model="upstage/solar-pro-3:free"):
    return {"model": model, "choices": [{"message": {"role": "assistant", "content": text}}]}


def tool_call(name, args, call_id="call_1"):
    return {"model": "qwen/qwen3-coder:free", "choices": [{"message": {
        "role": "assistant", "content": None,
        "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}}]}


@unittest.skipIf(o is None, "brain modules can't load here")
class OpenRouter(unittest.TestCase):
    def brain(self, replies):
        b = o.OpenRouterBrain.__new__(o.OpenRouterBrain)
        b.cfg, b.key = {}, "test"
        b.messages, b.contents = [], []
        b.last_used = 1e18
        b.on_tool = b.on_usage = b.on_text = None
        b.last_model = None
        sent = []

        def post(body):
            sent.append(json.loads(json.dumps(body)))      # a copy: the brain keeps changing its history
            return replies.pop(0)
        b._post = post
        return b, sent

    def test_free_auto_router_is_the_model(self):
        self.assertEqual(o.DEFAULT_MODEL, "openrouter/free")
        self.assertIn("openrouter", core.MODES)
        self.assertEqual(core.KEY_NAMES["openrouter"], "OPENROUTER_API_KEY")
        a = core.Assistant.__new__(core.Assistant)
        a.cfg = {"openrouter_model": "old/model:free"}         # an old saved model -> the free router
        self.assertEqual(a.current_model("openrouter"), "openrouter:openrouter/free")

    def test_tools_are_offered_in_openai_format(self):
        tools = o.tool_declarations()
        names = {x["function"]["name"] for x in tools}
        self.assertIn("open_app", names)
        self.assertIn("look_at_screen", names)
        self.assertIn("edit_file", names)
        self.assertTrue(all(x["type"] == "function" and x["function"]["parameters"]["type"] == "object" for x in tools))

    def test_tool_call_then_answer(self):
        b, sent = self.brain([tool_call("open_app", {"name": "notepad"}), answer("Notepad is open.")])
        with mock.patch.object(o.skills, "run_tool", return_value="Opened notepad.") as run:
            reply = b.respond("open notepad", spoken=True)
        run.assert_called_once_with("open_app", {"name": "notepad"})
        self.assertEqual(reply, "Notepad is open.")
        self.assertEqual(sent[0]["model"], "openrouter/free")
        self.assertEqual(sent[0]["messages"][0]["role"], "system")
        second = sent[1]["messages"]
        self.assertEqual(second[2]["tool_calls"][0]["id"], "call_1")                 # the call is sent back
        self.assertEqual(second[3], {"role": "tool", "tool_call_id": "call_1", "content": "Opened notepad."})
        self.assertEqual(b.last_model, "openrouter:upstage/solar-pro-3:free")       # the model that really answered
        self.assertEqual(b.messages[-1], {"role": "assistant", "content": "Notepad is open."})

    def test_failed_request_keeps_history_clean(self):
        b, _ = self.brain([])
        with self.assertRaises(Exception):
            b.respond("hi")
        self.assertEqual(b.contents, [])

    def test_screenshot_goes_back_as_image(self):
        msgs = o.result_messages("c1", [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAA"}},
            {"type": "text", "text": "Screenshot."}])
        self.assertEqual(msgs[0], {"role": "tool", "tool_call_id": "c1", "content": "Screenshot."})
        self.assertEqual(msgs[1]["content"][1]["image_url"]["url"], "data:image/jpeg;base64,AAA")

    def test_never_a_backup_and_never_falls_back(self):
        self.assertEqual(core.BACKUPS["openrouter"], ())
        for mode, backups in core.BACKUPS.items():
            self.assertNotIn("openrouter", backups, mode)

    def test_labels(self):
        import brain_smart
        self.assertEqual(brain_smart.model_label("openrouter:openrouter/free"), "OpenRouter Auto Free")
        self.assertEqual(brain_smart.model_label("openrouter:upstage/solar-pro-3:free"), "solar-pro-3 (OpenRouter Free)")
        self.assertTrue(brain_smart.model_tooltip("openrouter:openrouter/free"))
        self.assertTrue(brain_smart.model_tooltip("openrouter"))         # Settings > Startup AI Model

    def test_system_prompt_and_project_rules(self):
        b, sent = self.brain([answer("Hi.")])
        b.respond("hello", spoken=False)
        system = sent[0]["messages"][0]["content"]
        self.assertIn("OpenRouter Auto Free", system)
        self.assertNotIn("made by Anthropic", system)
        self.assertNotIn("made by Google", system)

    def test_project_work_claim_edit_and_log(self):
        root = _setup.temp_dir()
        (root / "App").mkdir()
        (root / "App" / "a.py").write_text("x = 1\n", encoding="utf-8")
        (root / "HANDOFF.md").write_text("# HANDOFF\n\n## Log\n\n", encoding="utf-8")
        edit = {"path": str(root / "App" / "a.py"), "old_text": "x = 1", "new_text": "x = 2"}
        replies = [tool_call("edit_file", edit, "c1"),
                   tool_call("claim_app", {"project_folder": str(root), "app": "App", "task": "x"}, "c2"),
                   tool_call("edit_file", edit, "c3"),
                   answer("Changed x to 2.")]
        b, sent = self.brain(replies)
        b.cfg = {"project_folders": [str(root)]}
        reply = b.respond("set x to 2 in App", spoken=False)
        self.assertEqual(reply, "Changed x to 2.")
        first = sent[1]["messages"][3]["content"]
        self.assertIn("claim_app", first)                              # refused before the claim
        self.assertIn("x = 2", (root / "App" / "a.py").read_text(encoding="utf-8"))
        self.assertIn("UNTESTED", (root / "HANDOFF.md").read_text(encoding="utf-8"))   # auto log
        system = sent[0]["messages"][0]["content"]
        self.assertIn("OpenRouter (via Orbi)", system)
        self.assertNotIn("Gemini (via Orbi)", system)

    def test_reopened_chat_becomes_history(self):
        b, sent = self.brain([answer("Yes.")])
        b.messages = [{"role": "user", "content": "[typed] hi"}, {"role": "assistant", "content": "Hello."}]
        b.respond("still there?", spoken=False)
        roles = [m["role"] for m in sent[0]["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])

    def test_rate_limit_is_explained_and_retried(self):
        b, _ = self.brain([])
        del b._post
        err = urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(b'{"error":{"message":"busy"}}'))
        with mock.patch.object(o.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(o.OpenRouterError) as cm:
                b._post({})
        self.assertIn("rate-limited", core.error_reason("OpenRouter", cm.exception))
        self.assertTrue(core.is_transient_busy(cm.exception))          # waits and retries like the others

    def test_error_in_a_200_answer_is_raised(self):
        b, _ = self.brain([])
        del b._post

        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        body = R(b'{"error": {"code": 404, "message": "No endpoints found that support tool use"}}')
        with mock.patch.object(o.urllib.request, "urlopen", return_value=body):
            with self.assertRaises(o.OpenRouterError) as cm:
                b._post({})
        self.assertIn("No endpoints", str(cm.exception))

    def test_bad_key_check(self):
        err = urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(b"{}"))
        with mock.patch.object(o.urllib.request, "urlopen", side_effect=err):
            ok, text = o.check("bad")
        self.assertFalse(ok)
        self.assertIn("rejected", text)

    def test_no_key_says_where_to_add_it(self):
        with mock.patch.object(core, "api_key", return_value=""):
            ok, text = core.check_key("openrouter", "openrouter:openrouter/free")
        self.assertFalse(ok)
        self.assertIn("OpenRouter API key", text)

    def test_voice_words_switch_to_it(self):
        import re
        self.assertTrue(re.search(core.OPENROUTER_WORDS, "use openrouter"))
        self.assertTrue(re.search(core.OPENROUTER_WORDS, "käytä openrouteria"))
        self.assertFalse(re.search(core.OPENROUTER_WORDS, "open the router settings"))


if __name__ == "__main__":
    unittest.main()
