import unittest
from unittest import mock
import _setup  # noqa: F401

from PySide6.QtWidgets import QApplication, QSlider

import skills
import tradfri_lights
from ui_home import HomeDialog

QT = QApplication.instance() or QApplication([])


class TestHomePanel(unittest.TestCase):
    def test_samsung_tv_tool_removed(self):
        self.assertNotIn("samsung_tv", skills.TOOLS)
        self.assertIn("ikea_lights", skills.TOOLS)

    def test_home_dialog_renders_light_sliders(self):
        cfg = {"tradfri_ip": "192.168.1.50", "tradfri_identity": "j"}
        fake_lights = {
            "ok": True,
            "lights": [
                {"id": 65537, "name": "Desk Lamp", "type": "light", "on": True, "brightness": 75},
                {"id": 65538, "name": "Ceiling", "type": "light", "on": False, "brightness": 0},
            ],
            "groups": [],
        }
        with mock.patch.object(tradfri_lights, "is_paired", return_value=True), \
                mock.patch.object(tradfri_lights, "list_raw", return_value=fake_lights):
            dlg = HomeDialog(None, cfg)
            dlg._render_lights(fake_lights)
            QT.processEvents()
            sliders = dlg.findChildren(QSlider)
            self.assertEqual(len(sliders), 2)
            self.assertEqual([s.value() for s in sliders], [75, 0])
            dlg.close()

    def test_fast_home_command_bypasses_ai_for_simple_lights(self):
        import core
        cfg = {"tradfri_ip": "10.10.10.103", "tradfri_identity": "j"}
        with mock.patch.object(tradfri_lights, "is_paired", return_value=True), \
                mock.patch.object(tradfri_lights, "control", return_value="Updated IKEA lights: all -> OFF") as l_ctrl:
            res = core.fast_home_command("turn off all lights", cfg)
        self.assertIn("OFF", res)
        l_ctrl.assert_called_once_with(cfg, action="off", target="all")

        # Normal chat is untouched
        self.assertIsNone(core.fast_home_command("explain how lights work in detail please", cfg))


if __name__ == "__main__":
    unittest.main()
