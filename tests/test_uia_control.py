import unittest
from types import SimpleNamespace
from unittest import mock

import _setup  # noqa: F401

import gui_control
import skills
import uia_control


class FakeEl:
    def __init__(self, name="", ctype=50033, aid="", cls="", rect=(0, 0, 0, 0), off=False):
        self.CurrentName = name
        self.CurrentControlType = ctype
        self.CurrentAutomationId = aid
        self.CurrentClassName = cls
        self.CurrentIsOffscreen = off
        self.CurrentBoundingRectangle = SimpleNamespace(
            left=rect[0], top=rect[1], right=rect[2], bottom=rect[3])
        self.children = []
        self.next = None

    def GetCurrentPattern(self, pid):
        raise Exception("no pattern")


class FakeWalker:
    def GetFirstChildElement(self, el):
        return el.children[0] if el.children else None

    def GetNextSiblingElement(self, el):
        return el.next


class FakeUia:
    RawViewWalker = FakeWalker()

    def ElementFromHandle(self, hwnd):
        return _tree()


def _link(parent, *children):
    parent.children = list(children)
    for a, b in zip(children, children[1:]):
        a.next = b
    return parent


def _tree():
    text = FakeEl("Hello", 50020, rect=(10, 40, 110, 60))
    pane = FakeEl("Panel", 50033, rect=(0, 20, 200, 200))
    button = FakeEl("OK", 50000, aid="okBtn", cls="QPushButton", rect=(10, 70, 60, 95))
    hidden = FakeEl("Hidden", 50000, rect=(0, 0, 1, 1), off=True)
    edit = FakeEl("Name", 50004, aid="nameEdit", rect=(10, 100, 150, 125))
    root = FakeEl("Notepad", 50032, cls="Notepad", rect=(0, 0, 200, 200))
    _link(pane, text)
    _link(root, pane, button, hidden, edit)
    return root


def _mod():
    return SimpleNamespace(
        IUIAutomationInvokePattern=object, IUIAutomationValuePattern=object,
        IUIAutomationExpandCollapsePattern=object, IUIAutomationTogglePattern=object,
        IUIAutomationSelectionItemPattern=object, IUIAutomationTextPattern=object,
        IUIAutomationScrollItemPattern=object)


class TestUiaControl(unittest.TestCase):
    def test_tools_registered_in_skills(self):
        self.assertIn("uia_tree", skills.TOOLS)
        self.assertIn("uia_action", skills.TOOLS)
        props = skills.TOOLS["uia_action"][2]["properties"]
        self.assertIn("automation_id", props)
        self.assertIn("invoke", props["action"]["enum"])

    def test_rows_walk_order_depth_and_offscreen(self):
        rows = uia_control._rows(FakeUia(), _tree(), 5, 100)
        self.assertEqual([r["name"] for r in rows], ["Notepad", "Panel", "Hello", "OK", "Name"])
        self.assertEqual([r["depth"] for r in rows], [0, 1, 2, 1, 1])
        self.assertEqual(rows[3]["type"], "Button")
        self.assertNotIn("Hidden", [r["name"] for r in rows])

        off_rows = uia_control._rows(FakeUia(), _tree(), 5, 100, include_offscreen=True)
        self.assertIn("Hidden", [r["name"] for r in off_rows])

    def test_rows_respects_max_elements_and_depth(self):
        self.assertEqual(len(uia_control._rows(FakeUia(), _tree(), 5, 2)), 2)
        shallow = uia_control._rows(FakeUia(), _tree(), 1, 100)
        self.assertEqual([r["name"] for r in shallow], ["Notepad", "Panel", "OK", "Name"])

    def test_pick_by_index_and_filters(self):
        rows = uia_control._rows(FakeUia(), _tree(), 5, 100)
        self.assertEqual(uia_control._pick(rows, index=3)["name"], "OK")
        self.assertIsNone(uia_control._pick(rows, index=99))
        self.assertEqual(uia_control._pick(rows, name="ok")["name"], "OK")
        self.assertEqual(uia_control._pick(rows, aid="nameedit")["name"], "Name")
        self.assertEqual(uia_control._pick(rows, ctype="button")["name"], "OK")
        self.assertEqual(uia_control._pick(rows, ctype="50004")["name"], "Name")
        self.assertIsNone(uia_control._pick(rows, name="missing"))

    def test_fmt_row(self):
        row = uia_control._rows(FakeUia(), _tree(), 5, 100)[3]
        line = uia_control._fmt_row(row)
        self.assertIn("[Button]", line)
        self.assertIn('"OK"', line)
        self.assertIn("id=okBtn", line)
        self.assertIn("(10,70,50x25)", line)

    def test_tree_output_with_filter(self):
        with mock.patch.object(uia_control, "_uia", return_value=(FakeUia(), None)), \
             mock.patch.object(uia_control, "_window_handle", return_value=(1, "Notepad")):
            out = uia_control.uia_tree(depth=5)
            self.assertIn("Window 'Notepad'", out)
            self.assertIn('0 [Window] "Notepad"', out)
            self.assertIn('3 [Button] "OK"', out)
            self.assertIn("uia_action", out)

            only_buttons = uia_control.uia_tree(depth=5, control_type="Button")
            self.assertIn('"OK"', only_buttons)
            self.assertNotIn('"Hello"', only_buttons)

    def test_action_index_targets_control(self):
        with mock.patch.object(uia_control, "_uia", return_value=(FakeUia(), None)), \
             mock.patch.object(uia_control, "_window_handle", return_value=(1, "Notepad")), \
             mock.patch.object(uia_control, "_perform", return_value="Invoked") as perf:
            res = uia_control.uia_action("invoke", index=3)
            self.assertIn("Invoked", res)
            self.assertIn('"OK"', res)
            self.assertEqual(perf.call_args[0][2], "invoke")

    def test_action_no_match_message(self):
        with mock.patch.object(uia_control, "_uia", return_value=(FakeUia(), None)), \
             mock.patch.object(uia_control, "_window_handle", return_value=(1, "Notepad")):
            res = uia_control.uia_action("invoke", name="does-not-exist")
            self.assertIn("No control matched", res)

    def test_action_missing_window(self):
        with mock.patch.object(uia_control, "_uia", return_value=(FakeUia(), None)), \
             mock.patch.object(uia_control, "_window_handle", return_value=(0, "")):
            res = uia_control.uia_action("invoke", window="nope")
            self.assertIn("No window matching", res)

    def test_perform_invoke_and_click_fallback(self):
        el = FakeEl("OK", 50000)
        row = {"rect": (10, 70, 60, 95)}
        mod = _mod()
        pat = mock.MagicMock()

        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "invoke", None, mod)
            self.assertIn("Invoked", out)
            pat.Invoke.assert_called_once()

        with mock.patch.object(uia_control, "_pattern", return_value=None), \
             mock.patch.object(gui_control, "mouse_action", return_value="Clicked") as click:
            out = uia_control._perform(el, row, "click", None, mod)
            self.assertIn("Clicked", out)
            click.assert_called_once_with("click", x=35, y=82)

    def test_perform_set_value_and_read_only(self):
        el = FakeEl("Name", 50004)
        row = {"rect": (0, 0, 10, 10)}
        mod = _mod()
        pat = SimpleNamespace(CurrentIsReadOnly=False, SetValue=mock.MagicMock())

        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "set_value", "Timi", mod)
            self.assertIn("Set value", out)
            pat.SetValue.assert_called_once_with("Timi")

        pat.CurrentIsReadOnly = True
        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "set_value", "x", mod)
            self.assertIn("read-only", out)

        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "set_value", None, mod)
            self.assertIn("needs a value", out)

    def test_perform_toggle_expand_and_unknown(self):
        el = FakeEl("Check", 50002)
        row = {"rect": (0, 0, 10, 10)}
        mod = _mod()
        pat = mock.MagicMock(CurrentToggleState=1, CurrentExpandCollapseState=1)

        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "toggle", None, mod)
            self.assertIn("now on", out)
            pat.Toggle.assert_called_once()

        with mock.patch.object(uia_control, "_pattern", return_value=pat):
            out = uia_control._perform(el, row, "expand", None, mod)
            self.assertIn("Expanded (expanded)", out)
            pat.Expand.assert_called_once()

        out = uia_control._perform(el, row, "nonsense", None, mod)
        self.assertIn("Unknown action", out)


if __name__ == "__main__":
    unittest.main()

