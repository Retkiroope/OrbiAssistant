import unittest
from unittest import mock
import _setup  # noqa: F401

import skills
import tradfri_lights


class TestTradfri(unittest.TestCase):
    def test_unpaired_returns_clear_setup_hint(self):
        with mock.patch.object(tradfri_lights.keystore, "load", return_value=""):
            msg = tradfri_lights.control({}, action="list")
        self.assertIn("TRÅDFRI", msg)
        self.assertIn("Settings", msg)

    def test_pair_saves_psk_in_keystore_not_config(self):
        cfg = {}
        fake = {"ok": True, "ip": "192.168.1.50", "identity": "jarvis-1", "psk": "secret-psk"}
        with mock.patch.object(tradfri_lights, "_run_cli", return_value=fake), \
                mock.patch.object(tradfri_lights.keystore, "save") as save_mock:
            ok, msg = tradfri_lights.pair("192.168.1.50", "ABC12345", cfg)
        self.assertTrue(ok)
        self.assertEqual(cfg["tradfri_ip"], "192.168.1.50")
        self.assertEqual(cfg["tradfri_identity"], "jarvis-1")
        self.assertNotIn("psk", str(cfg).lower())
        save_mock.assert_called_once_with(tradfri_lights.PSK_KEY, "secret-psk")

    def test_control_lights_on_and_list(self):
        cfg = {"tradfri_ip": "192.168.1.50", "tradfri_identity": "jarvis-1"}
        with mock.patch.object(tradfri_lights.keystore, "load", return_value="secret-psk"), \
                mock.patch.object(tradfri_lights, "_run_cli", return_value={
                    "ok": True, "changed": [{"name": "Desk Lamp", "on": True, "brightness": 80}]
                }):
            res = tradfri_lights.control(cfg, action="on", target="Desk", brightness=80)
        self.assertIn("Desk Lamp -> ON (80%)", res)
        self.assertIn("ikea_lights", skills.TOOLS)


if __name__ == "__main__":
    unittest.main()
