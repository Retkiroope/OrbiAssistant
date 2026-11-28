# "Can Jarvis use this folder?" (folder_access.py, user 25 Nov): the AI asks instead of refusing; Allow once /
# Allow & add to trusted / Block; Jarvis then continues the request with the folder open.
import unittest
from unittest import mock

import _setup

import core
import folder_access as fa
import skills
import watch


class FolderAccess(unittest.TestCase):
    def setUp(self):
        fa.reset()
        watch.reset_session_approvals()
        self.trusted = _setup.temp_dir()
        self.outside = _setup.temp_dir()
        self.cfg = {"project_folders": [str(self.trusted)]}
        self.asked = []

    def tearDown(self):
        fa.reset()

    def _answer(self, allowed, add=False):
        def ask(question, folder):
            self.asked.append((question, folder))
            return allowed, add
        return mock.patch.object(fa, "ask", ask)

    def test_tool_is_there_for_every_ai(self):
        self.assertIn("request_folder_access", skills.TOOLS)
        self.assertIn("request_folder_access", fa.DESC + str(skills.tool_definitions()))

    def test_trusted_folder_needs_no_question(self):
        with self._answer(True):
            r = fa.request(self.cfg, str(self.trusted / "a.txt"))
        self.assertIn("already allowed", r)
        self.assertEqual(self.asked, [])

    def test_blocked(self):
        with self._answer(False):
            r = fa.request(self.cfg, str(self.outside))
        self.assertIn("NO", r)
        self.assertEqual(fa.take(), [])
        self.assertNotIn(self.outside.resolve(), fa.trusted(self.cfg))

    def test_allow_once_opens_the_folder_for_this_session(self):
        with self._answer(True):
            r = fa.request(self.cfg, str(self.outside), "to read notes", write=True)
        self.assertIn("allowed", r)
        self.assertIn("change files", self.asked[0][0].lower() + "muokata")
        self.assertEqual(fa.take(), [str(self.outside.resolve())])
        self.assertEqual(fa.take(), [])                              # taken once
        self.assertIn(self.outside.resolve(), fa.trusted(self.cfg))
        self.assertNotIn(str(self.outside.resolve()), self.cfg["project_folders"])   # not saved
        self.assertIn(str(self.outside.resolve()), watch.SESSION_APPROVED_FOLDERS)
        from brain_claude_pro import project_folders
        self.assertIn(self.outside.resolve(), project_folders(self.cfg))
        with self._answer(False):                                    # same request: no second question
            self.assertIn("already allowed", fa.request(self.cfg, str(self.outside)))
        fa.end_request()                                             # request answered: closed again
        self.assertNotIn(self.outside.resolve(), fa.trusted(self.cfg))
        self.assertNotIn(str(self.outside.resolve()), watch.SESSION_APPROVED_FOLDERS)
        n = len(self.asked)
        with self._answer(False):                                    # next request asks again
            self.assertIn("NO", fa.request(self.cfg, str(self.outside)))
        self.assertEqual(len(self.asked), n + 1)

    def test_allow_and_add_saves_it(self):
        with self._answer(True, add=True), mock.patch.object(core, "save_config", lambda cfg: None):
            fa.request(self.cfg, str(self.outside))
        self.assertIn(str(self.outside.resolve()), self.cfg["project_folders"])

    def test_jarvis_continues_after_access(self):
        calls = []

        class B:
            def respond(self, text, spoken=True):
                calls.append(text)
                if len(calls) == 1:
                    fa._PENDING.append("C:\\X")
                    return "Asking."
                return "Here is the list."

        a = core.Assistant.__new__(core.Assistant)
        a._stop_waiting = False
        b = B()
        reply = a._after_access(b, b.respond("list C:\\X"), True)
        self.assertEqual(reply, "Here is the list.")
        self.assertIn("allowed access to C:\\X", calls[1])

    def test_opencode_blocks_other_folders(self):
        import json
        import brain_opencode as bo
        perm = bo.folder_permission([self.trusted])
        rules = perm["external_directory"]
        self.assertEqual(rules["*"], "deny")
        self.assertEqual(rules[str(self.trusted).replace("\\", "/") + "/*"], "allow")
        with mock.patch.object(bo.edition, "shell_on", lambda cfg=None: False):     # public Jarvis, shell off
            env = bo.run_env("m", {"permission": perm})
        merged = json.loads(env["OPENCODE_CONFIG_CONTENT"])["permission"]
        self.assertEqual(merged["bash"], "deny")                     # merged, not replaced
        self.assertEqual(merged["external_directory"]["*"], "deny")


    def test_skills_confirm_is_a_real_yes_no(self):
        # app.py: skills.confirm must not be the (allowed, add) tuple, which is always "true"
        import app  # noqa: F401
        src = (_setup.HERE / "app.py").read_text(encoding="utf-8")
        self.assertIn("skills.confirm = lambda question: bool(self._confirm_from_worker(question)[0])", src)


if __name__ == "__main__":
    unittest.main()
