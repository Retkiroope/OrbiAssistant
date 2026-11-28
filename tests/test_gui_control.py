import sys
import unittest
from unittest import mock

import _setup  # noqa: F401
from PIL import Image

import gui_control
import skills


def _fake_user32(width=1920, height=1080):
    u32 = mock.MagicMock()

    def _metrics(idx):
        return {0: width, 1: height, 76: 0, 77: 0, 78: width, 79: height}.get(idx, 0)

    u32.GetSystemMetrics.side_effect = _metrics
    u32.GetAsyncKeyState.return_value = 0
    return u32


class TestGuiControl(unittest.TestCase):
    def test_tools_registered_in_skills(self):
        for name in ("mouse_action", "keyboard_action", "window_action"):
            self.assertIn(name, skills.TOOLS)
        props = skills.TOOLS["look_at_screen"][2]["properties"]
        self.assertIn("grid", props)

    def test_resolve_coords_normalized_and_clamped(self):
        u32 = _fake_user32(2001, 1001)
        with mock.patch.object(gui_control, "_user32", return_value=u32), \
             mock.patch.object(gui_control, "MAC", False):
            self.assertEqual(gui_control._resolve_coords(500, 500, normalized=True), (1000, 500))
            self.assertEqual(gui_control._resolve_coords(9999, -50, normalized=False), (2000, 0))

    def test_mouse_click_and_failsafe(self):
        u32 = _fake_user32()
        with mock.patch.object(gui_control, "_user32", return_value=u32), \
             mock.patch.object(gui_control, "MAC", False), \
             mock.patch("gui_control.time.sleep"):
            res = gui_control.mouse_action("click", x=500, y=500, normalized=True)
            self.assertIn("Clicked", res)
            u32.SetCursorPos.assert_called_once()
            u32.SendInput.assert_called_once()

            u32.GetAsyncKeyState.return_value = 0x8000
            aborted = gui_control.mouse_action("click", x=10, y=10)
            self.assertIn("Escape", aborted)

    def test_keyboard_type_unicode_and_hotkey(self):
        u32 = _fake_user32()
        with mock.patch.object(gui_control, "_user32", return_value=u32), \
             mock.patch.object(gui_control, "MAC", False):
            res = gui_control.keyboard_action("type", text="ä\n\t")
            self.assertIn("Typed 3", res)
            self.assertEqual(u32.SendInput.call_count, 1)
            self.assertEqual(u32.SendInput.call_args[0][0], 6)

            res2 = gui_control.keyboard_action("hotkey", keys="ctrl+c")
            self.assertIn("Pressed ctrl+c", res2)
            self.assertEqual(u32.SendInput.call_args[0][0], 4)

            bad = gui_control.keyboard_action("press", keys="not_a_real_key_xyz")
            self.assertIn("Unknown key", bad)

    def test_window_action_list_active_and_focus(self):
        u32 = _fake_user32()
        u32.GetForegroundWindow.return_value = 101
        u32.GetWindowTextLengthW.return_value = 9
        with mock.patch.object(gui_control, "_user32", return_value=u32), \
             mock.patch.object(gui_control, "MAC", False), \
             mock.patch.object(gui_control, "_list_windows", return_value=[(101, "Book.xlsx - Excel"), (202, "Notepad")]), \
             mock.patch.object(gui_control, "_focus_hwnd") as focus_mock:
            lst = gui_control.window_action("list")
            self.assertIn("* Book.xlsx - Excel", lst)
            self.assertIn("Notepad", lst)

            foc = gui_control.window_action("focus", title="notepad")
            self.assertIn("Focused 'Notepad'", foc)
            focus_mock.assert_called_once_with(202)

            miss = gui_control.window_action("focus", title="does-not-exist")
            self.assertIn("No window matching", miss)

    def test_draw_coordinate_grid_preserves_size(self):
        img = Image.new("RGB", (640, 360), (20, 20, 20))
        out = gui_control.draw_coordinate_grid(img)
        self.assertEqual(out.size, (640, 360))
        self.assertEqual(out.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
