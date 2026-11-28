import unittest
from unittest import mock
import _setup  # noqa: F401

from PySide6.QtWidgets import QApplication
import sys
app = QApplication.instance() or QApplication(sys.argv)

from ui_widgets import ActivityDrawer


class TestActivityDrawer(unittest.TestCase):
    def test_drawer_flow(self):
        drawer = ActivityDrawer()
        drawer.show()
        self.assertFalse(drawer.toggle_btn.isVisible())
        self.assertFalse(drawer.card.isVisible())

        # 1. Step start
        drawer.handle_event({"type": "start", "name": "view_file", "desc": "Reading app.py", "cmd": "Get-Content app.py"})
        self.assertTrue(drawer.toggle_btn.isVisible())
        self.assertEqual(len(drawer.steps), 1)
        self.assertEqual(drawer.steps[0]["status"], "running")

        # 2. Step done
        drawer.handle_event({"type": "done", "name": "view_file", "desc": "Reading app.py", "duration": 0.4})
        self.assertEqual(drawer.steps[0]["status"], "done")
        self.assertEqual(drawer.steps[0]["duration"], 0.4)

        # 3. Step skipped (stuck loop)
        drawer.handle_event({"type": "skipped", "name": "run_command", "desc": "Get-Content stuck", "cmd": "Get-Content"})
        self.assertEqual(len(drawer.steps), 2)
        self.assertEqual(drawer.steps[1]["status"], "skipped")

        # 4. Toggle expand & open popup window
        drawer.toggle()
        self.assertTrue(drawer.expanded)
        self.assertTrue(drawer.card.isVisible())
        self.assertTrue(drawer.pop_btn.isVisible())
        drawer.open_popup()
        self.assertIsNotNone(drawer._popup)
        self.assertTrue(drawer._popup.isVisible())
        drawer.handle_event({"type": "start", "name": "edit_file", "desc": "Editing app.py", "cmd": "app.py"})
        self.assertIn("3", drawer._popup.summary.text())
        drawer._popup.close()
        drawer.close()

        # 5. Finish turn
        drawer.finish_turn()
        self.assertIn("steps", drawer.toggle_btn.text().lower())

        # 6. Clear for new turn
        drawer.clear_steps()
        self.assertEqual(len(drawer.steps), 0)
        self.assertFalse(drawer.toggle_btn.isVisible())
        self.assertFalse(drawer.card.isVisible())


if __name__ == "__main__":
    unittest.main()


class FollowNewest(unittest.TestCase):
    """Live Steps lists show the newest step; scrolling up stops that until you scroll back down (26 Nov)."""

    def test_list_follows_newest_step(self):
        from ui_widgets import ActivityDrawer, StepsPopup
        d = ActivityDrawer()
        d.resize(400, 300)
        d.show()
        d.toggle()
        pop = StepsPopup(d)
        pop.resize(500, 250)
        pop.show()
        for i in range(25):
            d.handle_event({"type": "start", "desc": f"Step {i}", "cmd": "dir"})
            pop.sync()
            for _ in range(3):
                app.processEvents()
        for area in (d._scroll, pop.scroll):
            sb = area.verticalScrollBar()
            self.assertGreater(sb.maximum(), 0)
            self.assertEqual(sb.value(), sb.maximum())
        sb = pop.scroll.verticalScrollBar()
        sb.setValue(0)                                   # you scroll up to read
        d.handle_event({"type": "start", "desc": "Step new", "cmd": "dir"})
        pop.sync()
        for _ in range(3):
            app.processEvents()
        self.assertEqual(sb.value(), 0)                  # it doesn't jump
        sb.setValue(sb.maximum())                        # back to the bottom: follows again
        d.handle_event({"type": "start", "desc": "Step newer", "cmd": "dir"})
        pop.sync()
        for _ in range(3):
            app.processEvents()
        self.assertEqual(sb.value(), sb.maximum())
        pop.close()
        d.close()

    def test_voice_popup_shrinks_immediately_when_steps_closed(self):
        import ui_popup
        p = ui_popup.VoicePopup(lambda _t: None, lambda: None, lambda: None)
        p.show_draft("test", "Right Ctrl")
        p.show_status("Working...")
        for i in range(6):
            p.steps.handle_event({"type": "start", "desc": f"Step {i}"})
            p.steps.handle_event({"type": "done", "duration": 0.2})
        app.processEvents()
        h_before = p.height()
        p.steps.toggle()
        p._regrow_any()
        app.processEvents()
        self.assertGreater(p.height(), h_before)
        p.steps.toggle()
        p._regrow_any()
        app.processEvents()
        self.assertEqual(p.height(), h_before)
        p.close()

