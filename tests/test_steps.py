# steps.py: the real step in Jarvis's status line while Claude Pro / Antigravity work (user, 24 Nov).
import unittest
import _setup  # noqa: F401
import lang
import steps


class Steps(unittest.TestCase):
    def setUp(self):
        from unittest import mock
        p = mock.patch.object(lang, "CFG", {"language": "en-US"})
        p.start()
        self.addCleanup(p.stop)

    def test_claude_code_tools(self):
        self.assertEqual(steps.describe("Read", {"file_path": r"C:\AHK\jarvis\app.py"}), "Reading app.py")
        self.assertEqual(steps.describe("Edit", {"file_path": "C:/AHK/jarvis/core.py"}), "Editing core.py")
        self.assertEqual(steps.describe("Bash", {"command": "python -m unittest"}), "Running automated tests  (python -m unittest)")
        self.assertEqual(steps.describe("WebSearch", {"query": "weather Helsinki"}), "Searching the web: weather Helsinki")
        self.assertEqual(steps.describe("WebFetch", {"url": "https://ai.google.dev/pricing"}), "Reading web page ai.google.dev")
        self.assertEqual(steps.describe("Grep", {"pattern": "on_tool"}), "Searching files (on_tool)")

    def test_antigravity_tools(self):
        self.assertEqual(steps.describe("view_file", {"AbsolutePath": r"C:\AHK\HANDOFF.md"}), "Reading HANDOFF.md")
        self.assertEqual(steps.describe("run_command", {"CommandLine": "x" * 100})[:12], "Running: xxx")
        self.assertTrue(steps.describe("run_command", {"CommandLine": "x" * 100}).endswith("…"))
        self.assertIsNone(steps.describe("call_mcp_tool", {}))       # Jarvis's own tools have their own status
        self.assertIsNone(steps.describe("mcp__orbi__open_app", {}))

    def test_describe_step_unwraps_mcp_and_skips_empty(self):
        self.assertIsNone(steps.describe_step("", {}))               # no fake "Task" rows for empty metadata steps
        self.assertEqual(
            steps.describe_step("call_mcp_tool", {"ToolName": "claim_app", "Arguments": {"app": "minigolf"}}),
            "Locking project: minigolf",
        )
        self.assertEqual(
            steps.describe_step("call_mcp_tool", {"ToolName": "open_app", "Arguments": {"name": "Chrome"}}),
            "Opening Chrome",
        )
        self.assertEqual(
            steps.describe_step("mcp__orbi__look_at_screen", {}),
            "Looking at the screen",
        )
        self.assertEqual(
            steps.describe_step("update_focus", {"focus": "Building minigolf physics"}),
            "Building minigolf physics",
        )
        self.assertEqual(
            steps.describe_step("invoke_subagent", {"Role": "Code Reviewer"}),
            "Helper (Code Reviewer)",
        )


if __name__ == "__main__":
    unittest.main()
