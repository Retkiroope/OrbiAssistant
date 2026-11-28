# Jarvis Free on a Mac: key mapping, volume / power / apps through macOS commands, startup LaunchAgent.
# Runs anywhere: the Mac commands are caught, nothing is started.
import plistlib
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _setup  # noqa: F401
import mac_keys
import skills
import startup


class MacKeys(unittest.TestCase):
    def test_mapping(self):
        self.assertEqual(mac_keys.VK_TO_MAC[0x41], 0x00)          # A
        self.assertEqual(mac_keys.VK_TO_MAC[0x5A], 0x06)          # Z
        self.assertEqual(mac_keys.VK_TO_MAC[0xA5], 0x3D)          # Right Alt -> Right Option
        self.assertEqual(mac_keys.VK_TO_MAC[0x70], 0x7A)          # F1
        self.assertEqual(mac_keys.NAMES[0xA5], "Right Option")

    def test_down_without_quartz_is_false(self):
        with mock.patch.object(mac_keys, "CGEventSourceKeyState", None):
            self.assertFalse(mac_keys.down(0xA5))
        with mock.patch.object(mac_keys, "CGEventSourceKeyState", lambda s, c: c == 0x3D):
            self.assertTrue(mac_keys.down(0xA5))
            self.assertFalse(mac_keys.down(0x41))


class MacSkills(unittest.TestCase):
    def setUp(self):
        self.osa, self.ran = [], []
        self.p = [mock.patch.object(skills, "MAC", True),
                  mock.patch.object(skills, "_osa", lambda s: (self.osa.append(s), "40")[1]),
                  mock.patch.object(skills.subprocess, "Popen", lambda a, **k: self.ran.append(a)),
                  mock.patch.object(skills.subprocess, "run",
                                    lambda a, **k: self.ran.append(a) or types.SimpleNamespace(returncode=0)),
                  mock.patch.object(skills, "confirm", lambda q: True),
                  mock.patch.dict(skills.CFG, {"app_aliases": {"laskin": "Calculator"}})]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_volume(self):
        skills.set_volume("set", 30)
        self.assertIn("set volume output volume 30 without output muted", self.osa)
        skills.set_volume("up", 10)
        self.assertIn("set volume output volume 50", self.osa)       # 40 + 10
        self.assertEqual(skills.set_volume("mute"), "Muted.")

    def test_apps_and_power(self):
        skills.open_app("laskin")
        self.assertEqual(self.ran[-1], ["open", "-a", "Calculator"])
        skills.power("lock")
        self.assertEqual(self.ran[-1], ["pmset", "displaysleepnow"])
        skills.power("shutdown")
        self.assertEqual(self.osa[-1], 'tell application "System Events" to shut down')


class MacStartup(unittest.TestCase):
    def test_launch_agent(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(startup, "MAC", True), mock.patch.object(startup, "startup_dir", lambda: d):
            self.assertEqual(startup.set_enabled(True), (True, ""))
            self.assertTrue(startup.enabled())
            plist = plistlib.loads(Path(startup.link_path()).read_bytes())
            self.assertTrue(plist["RunAtLoad"])
            self.assertIn("--minimized", plist["ProgramArguments"])
            startup.set_enabled(False)
            self.assertFalse(startup.enabled())


if __name__ == "__main__":
    unittest.main()
