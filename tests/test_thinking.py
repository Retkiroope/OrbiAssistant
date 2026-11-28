# The AI's in-between texts are thinking: shown closed in the chat, never spoken or sent back (user, 24 Nov).
import io
import json
import sys
import unittest
from unittest import mock
import _setup  # noqa: F401

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

import chats
import thinking
from ui_widgets import Chat


class FakeProc:
    def __init__(self, events):
        self.stdout = io.StringIO("".join(json.dumps(e) + "\n" for e in events))
        self.stderr = io.StringIO("")
        self.returncode = 0

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


class Thinking(unittest.TestCase):
    def test_segments_split_and_strip(self):
        text = thinking.from_segments(["Let me check the file.", "", "Now reading app.py.", "It works now."])
        think, answer = thinking.split(text)
        self.assertEqual(answer, "It works now.")
        self.assertIn("Let me check", think)
        self.assertEqual(thinking.strip(text), "It works now.")
        self.assertEqual(thinking.from_segments(["Only answer."]), "Only answer.")
        self.assertEqual(thinking.split("plain"), ("", "plain"))

    def test_chat_shows_thinking_closed_and_copy_has_only_the_answer(self):
        c = Chat()
        c.add("jarvis", thinking.join("Let me check.", "All good."), "opencode:x", save=False)
        btn, body = c.thinking_parts[-1]
        self.assertFalse(btn.isChecked())
        self.assertFalse(body.isVisibleTo(c))          # closed by default
        btn.click()
        self.assertTrue(body.isVisibleTo(c))
        from PySide6.QtGui import QTextDocumentFragment     # Modern look shows answers as rich text (28 Nov upgrade)
        labels = [QTextDocumentFragment.fromHtml(w.text()).toPlainText().strip() for w in c.findChildren(type(body))]
        self.assertIn("All good.", labels)
        self.assertFalse(any(thinking.OPEN in x for x in labels))

    def test_reopened_chat_memory_has_no_thinking(self):
        mem = chats.memory([{"role": "user", "text": "hi"},
                            {"role": "jarvis", "text": thinking.join("Let me check.", "Hello.")}])
        self.assertEqual(mem[-1]["content"], "Hello.")

    def test_opencode_text_before_a_tool_is_thinking(self):
        import brain_opencode as oc
        events = [{"type": "text", "part": {"type": "text", "text": "Let me look at the file."}},
                  {"type": "tool_use", "part": {"type": "tool_use", "tool_name": "read", "input": {"path": "x"}}},
                  {"type": "step_finish", "part": {"type": "step_finish"}},
                  {"type": "text", "part": {"type": "text", "text": "The file is fine."}}]
        b = oc.OpenCodeBrain({})
        with mock.patch.object(oc.subprocess, "Popen", lambda *a, **k: FakeProc(events)), \
                mock.patch.object(oc.OpenCodeBrain, "_command", lambda self, *a: ["opencode"]):
            reply = b._run("check x", False, oc.DEFAULT_MODEL)
        think, answer = thinking.split(reply)
        self.assertEqual(answer, "The file is fine.")
        self.assertIn("Let me look", think)


if __name__ == "__main__":
    unittest.main()
