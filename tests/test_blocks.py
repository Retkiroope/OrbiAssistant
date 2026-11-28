"""Unit tests for orbi_blocks.py (Block-Based Quick Bar Builder + More OrbiTools catalog)
and actual fast_commands.py routing for every verified block.
"""
import unittest
from unittest import mock
import _setup  # noqa: F401

import orbi_blocks
import orbi_combos
import fast_commands


class TestOrbiBlocksCatalog(unittest.TestCase):
    def test_every_block_emits_verified_offline_step_and_routes_in_fast_commands(self):
        """Every single block in ORBITOOLS_BLOCKS must produce a command that actually matches
        fast_commands.py / home_fast.py / orbi_combos.py (not just a regex preview!)."""
        sample_values = {
            "open_app": "Spotify",
            "close_app": "Notepad",
            "volume_set": "50",
            "lights_action": "toggle lights",
            "timer_set": "5m",
            "wait_sec": "2",
            "youtube_search": "lofi beats",
            "google_search": "weather today",
            "remember_note": "buy milk",
            "open_folder": "downloads",
            "open_website": "github.com",
            "window_min": "Chrome",
            "window_max": "Chrome",
            "window_focus": "Spotify",
            "vol_up_by": "15",
            "vol_down_by": "15",
            "roll_dice": "d20",
            "orbi_panel": "open orbi settings",
        }
        cfg = {"fast_commands": True}
        ui_actions = []

        import contextlib
        patches = [
            mock.patch.object(fast_commands.skills, "open_app", return_value="Opened app."),
            mock.patch.object(fast_commands.skills, "close_app", return_value="Closed app."),
            mock.patch.object(fast_commands.skills, "set_volume", return_value="Volume set."),
            mock.patch.object(fast_commands.skills, "media_control", return_value="Media ok."),
            mock.patch.object(fast_commands.skills, "set_timer", return_value="Timer set."),
            mock.patch.object(fast_commands.skills, "get_timers", return_value="Timers ok."),
            mock.patch.object(fast_commands.skills, "cancel_timers", return_value="Cancelled."),
            mock.patch.object(fast_commands.skills, "play_on_youtube", return_value="YouTube ok."),
            mock.patch.object(fast_commands.skills, "web_search_in_browser", return_value="Google ok."),
            mock.patch.object(fast_commands.skills, "remember", return_value="Remembered."),
            mock.patch.object(fast_commands.skills, "recall", return_value="Notes ok."),
            mock.patch.object(fast_commands.skills, "open_folder", return_value="Folder ok."),
            mock.patch.object(fast_commands.skills, "open_website", return_value="Web ok."),
            mock.patch.object(fast_commands.skills, "window_action", return_value="Window ok."),
            mock.patch.object(fast_commands.skills, "get_datetime", return_value="12:00."),
            mock.patch.object(fast_commands.skills, "system_status", return_value="CPU 5%."),
            mock.patch.object(fast_commands.skills, "take_screenshot", return_value="Screenshot ok."),
            mock.patch.object(fast_commands.skills, "show_desktop", return_value="Desktop ok."),
            mock.patch.object(fast_commands.skills, "power", return_value="Power ok."),
            mock.patch.object(fast_commands.skills, "empty_recycle_bin", return_value="Bin emptied."),
            mock.patch.object(fast_commands.skills, "clipboard", return_value="Clipboard ok."),
            mock.patch.object(fast_commands.home_fast, "fast_home_command", side_effect=lambda raw, c: "Lights ok." if "light" in raw.lower() else None),
        ]
        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            for spec in orbi_blocks.ORBITOOLS_BLOCKS:
                val = "" if spec.kind == "action" else sample_values[spec.id]
                step = orbi_blocks.make_step(spec, val)
                self.assertIsNotNone(step, f"make_step returned None for {spec.id}")
                self.assertTrue(step.command.strip(), f"empty command for {spec.id}")

                info = orbi_blocks.preview_chain_info(step.command, cfg)
                self.assertTrue(info["offline"], f"preview_chain_info marked {spec.id} ('{step.command}') non-offline")

                if spec.id == "wait_sec":
                    self.assertEqual(orbi_combos.parse_wait_seconds(step.command), 2.0)
                    continue

                res = fast_commands.fast_command(step.command, cfg, ui_action=ui_actions.append)
                self.assertIsNotNone(
                    res,
                    f"Block '{spec.id}' emitted '{step.command}' which returned None from fast_commands.fast_command!",
                )

    def test_pinning_promotes_more_blocks_to_main(self):
        cfg = {}
        params_before, actions_before = orbi_blocks.main_blocks(cfg)
        self.assertNotIn("screenshot", [b.id for b in actions_before])
        self.assertNotIn("open_folder", [b.id for b in params_before])

        self.assertTrue(orbi_blocks.toggle_pinned_block(cfg, "screenshot"))
        self.assertTrue(orbi_blocks.toggle_pinned_block(cfg, "open_folder"))
        params_after, actions_after = orbi_blocks.main_blocks(cfg)
        self.assertIn("screenshot", [b.id for b in actions_after])
        self.assertIn("open_folder", [b.id for b in params_after])

        self.assertFalse(orbi_blocks.toggle_pinned_block(cfg, "screenshot"))
        _, actions_unpinned = orbi_blocks.main_blocks(cfg)
        self.assertNotIn("screenshot", [b.id for b in actions_unpinned])

    def test_chain_roundtrip_and_defaults(self):
        steps = [
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["open_app"], "Spotify"),
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["wait_sec"], "2"),
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["play_pause"]),
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["volume_set"], "40"),
        ]
        cmd = orbi_blocks.chain_to_command(steps)
        self.assertEqual(cmd, "open Spotify and wait 2s and play pause and volume 40%")
        parsed = orbi_blocks.parse_command_to_chain(cmd)
        self.assertEqual([s.block_id for s in parsed], ["open_app", "wait_sec", "play_pause", "volume_set"])
        self.assertTrue(orbi_blocks.preview_chain_info(cmd)["offline"])

        # Every default Quick Bar item must parse into structured non-custom blocks
        for item in orbi_combos.DEFAULT_QUICK_ITEMS:
            parsed_default = orbi_blocks.parse_command_to_chain(item["cmd"])
            self.assertTrue(parsed_default)
            for st in parsed_default:
                self.assertNotEqual(st.block_id, "custom", f"Default item '{item['cmd']}' fell back to custom")

    def test_quick_bar_item_schema_matches_orbi_combos(self):
        steps = [
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["open_app"], "Spotify"),
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["wait_sec"], "2"),
            orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["play_pause"]),
        ]
        cmd = orbi_blocks.chain_to_command(steps)
        cfg = {}
        entry = {
            "id": "q_music_mode",
            "label": "Music Mode",
            "icon": "⚡",
            "cmd": cmd,
            "trigger": "music mode",
            "accent": "lime",
        }
        with mock.patch("core.save_config"):
            orbi_combos.save_quick_items(cfg, [entry])
            loaded = orbi_combos.load_quick_items(cfg)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0]["cmd"], cmd)
            self.assertEqual(orbi_combos.find_matching_combo("music mode", cfg), cmd)
            orbi_combos.record_quick_usage(cfg, cmd)
            ranked = orbi_combos.ranked_quick_items(cfg, loaded)
            self.assertEqual(ranked[0]["id"], "q_music_mode")

    def test_presets_include_user_aliases(self):
        cfg = {"app_aliases": {"MyEditor": "C:\\Tools\\ed.exe"}, "website_aliases": {"myportal": "https://example.com"}}
        app_presets = orbi_blocks.presets_for_block(orbi_blocks.BLOCKS_BY_ID["open_app"], cfg)
        self.assertEqual(app_presets[0], "MyEditor")
        web_presets = orbi_blocks.presets_for_block(orbi_blocks.BLOCKS_BY_ID["open_website"], cfg)
        self.assertEqual(web_presets[0], "myportal")

    def test_percent_and_seconds_sanitization(self):
        s1 = orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["volume_set"], "150%")
        self.assertEqual(s1.command, "volume 100%")
        s2 = orbi_blocks.make_step(orbi_blocks.BLOCKS_BY_ID["wait_sec"], "2.5 sec")
        self.assertEqual(s2.command, "wait 2.5s")


if __name__ == "__main__":
    unittest.main()
