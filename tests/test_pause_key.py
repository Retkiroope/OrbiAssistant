# Pause key opens Jarvis (pause_key.py). Run: python -m unittest discover -s tests (from jarvis)
import unittest
from unittest import mock
import _setup  # noqa: F401
import pause_key


class PauseKeyTest(unittest.TestCase):
    def test_one_open_per_press(self):
        k = pause_key.PauseKey()
        self.assertTrue(k.down())
        self.assertFalse(k.down())          # key repeat while held
        self.assertFalse(k.down())
        k.up()
        self.assertTrue(k.down())           # next press opens again

    def test_watches_the_pause_key(self):
        self.assertEqual(pause_key.VK_PAUSE, 0x13)

    def test_open_does_nothing_when_jarvis_runs(self):
        with mock.patch.object(pause_key, "mutex_exists", return_value=True), \
             mock.patch.object(pause_key.subprocess, "Popen") as popen, \
             mock.patch.object(pause_key, "log"):
            pause_key.open_jarvis()
        popen.assert_not_called()

    def test_open_starts_jarvis_minimized(self):
        with mock.patch.object(pause_key, "mutex_exists", return_value=False), \
             mock.patch.object(pause_key.subprocess, "Popen") as popen, \
             mock.patch.object(pause_key, "log"):
            pause_key.open_jarvis()
        args = popen.call_args[0][0]
        self.assertTrue(args[1].endswith("Orbi.pyw"))
        self.assertIn("--minimized", args)

    def test_set_enabled_saves_flag_and_starts_or_stops(self):
        cfg = {}
        with mock.patch.object(pause_key, "start") as start, mock.patch.object(pause_key, "stop") as stop, \
             mock.patch.object(pause_key, "set_startup", return_value=(True, "")) as link:
            self.assertEqual(pause_key.set_enabled(cfg, True), (True, ""))
            self.assertTrue(cfg["pause_key"])
            start.assert_called_once(); link.assert_called_with(True)
            pause_key.set_enabled(cfg, False)
            self.assertFalse(cfg["pause_key"])
            stop.assert_called_once(); link.assert_called_with(False)

    def test_key_rules(self):
        self.assertTrue(pause_key.key_ok(0x13)[0])
        self.assertTrue(pause_key.key_ok(0x78)[0])             # F9
        self.assertFalse(pause_key.key_ok(0xA3)[0])            # Right Ctrl
        self.assertFalse(pause_key.key_ok(0x01)[0])            # left mouse
        self.assertFalse(pause_key.key_ok(0x78, talk_vk=0x78)[0])
        self.assertFalse(pause_key.key_ok("x")[0])

    def test_open_vk_default_and_bad_values(self):
        self.assertEqual(pause_key.open_vk({}), 0x13)
        self.assertEqual(pause_key.open_vk({"open_key": 0x78}), 0x78)
        self.assertEqual(pause_key.open_vk({"open_key": 0x1B}), 0x13)    # Esc not allowed -> Pause

    def test_helper_reads_key_from_config(self):
        import json
        d = _setup.temp_dir()
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"open_key": 0x91}))           # Scroll Lock
        with mock.patch.object(pause_key, "CONFIG", str(cfg)), \
             mock.patch.dict(pause_key._cfg_cache, {"mtime": None, "vk": 0x13}):
            self.assertEqual(pause_key.config_vk(), 0x91)


if __name__ == "__main__":
    unittest.main()
