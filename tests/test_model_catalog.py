"""Unit tests for engine/model_catalog.py, updated built-in models, and desktop_host model routes."""
from __future__ import annotations

import json
import os
import sys
import unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE_DIR = os.path.join(ROOT, "engine")
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

import brain_antigravity  # noqa: E402
import brain_gemini  # noqa: E402
import brain_openrouter  # noqa: E402
import desktop_host  # noqa: E402
import local_ai  # noqa: E402
import model_catalog  # noqa: E402
import orbi_engine  # noqa: E402
import usage  # noqa: E402


class TestModelCatalogAndUpdates(unittest.TestCase):
    def test_builtin_models_include_newest_dec_2026_lineup(self) -> None:
        self.assertEqual(brain_gemini.DEFAULT_MODEL, "gemini-4-hydrogen")
        gem_ids = [m[0] for m in brain_gemini.MODELS]
        for expected in ("gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon", "gemini-3.8-flash"):
            self.assertIn(expected, gem_ids)

        claude_ids = [m[0] for m in usage.MODELS]
        self.assertIn("claude-fable-5-2", claude_ids)
        self.assertIn("claude-opus-5-5", claude_ids)

        ag_free = [m[0] for m in brain_antigravity.models_for_plan({"model_set": "free"})]
        self.assertIn("gemini-4-hydrogen-medium", ag_free)
        self.assertNotIn("gemini-3.8-flash-medium", ag_free)

        local_ids = [m[0] for m in local_ai.MODELS]
        self.assertIn("qwen3:4b", local_ids)
        self.assertIn("gemma4:e4b", local_ids)

    def test_add_remove_custom_model_merges_into_models_for_and_brains(self) -> None:
        cfg: dict = {}
        model_catalog.add_custom_model(
            cfg,
            "gemini",
            "gemini-4.5-preview",
            name="Gemini 4.5 Preview",
            desc="Future model",
            save_fn=lambda _c: None,
        )
        model_catalog.add_custom_model(
            cfg,
            "openrouter",
            "deepseek/deepseek-r2:free",
            name="DeepSeek R2 Free",
            save_fn=lambda _c: None,
        )

        # Appears in models_for
        gem_menu = [m[0] for m in orbi_engine.models_for("gemini", cfg)]
        self.assertIn("gemini-4.5-preview", gem_menu)
        or_menu = [m[0] for m in orbi_engine.models_for("openrouter", cfg)]
        self.assertIn("deepseek/deepseek-r2:free", or_menu)

        # Brains actually accept the user-added model instead of falling back
        cfg["gemini_model"] = "gemini-4.5-preview"
        gb = brain_gemini.GeminiBrain(cfg)
        self.assertEqual(gb.model, "gemini-4.5-preview")

        cfg["openrouter_model"] = "deepseek/deepseek-r2:free"
        ob = brain_openrouter.OpenRouterBrain(cfg)
        self.assertEqual(ob.model, "deepseek/deepseek-r2:free")

        # Removing reverts brain back to default
        model_catalog.remove_custom_model(cfg, "gemini", "gemini-4.5-preview", save_fn=lambda _c: None)
        self.assertEqual(gb.model, brain_gemini.DEFAULT_MODEL)
        self.assertNotIn("gemini-4.5-preview", [m[0] for m in orbi_engine.models_for("gemini", cfg)])

    def test_search_models_filters_by_query_free_and_marks_added(self) -> None:
        cfg: dict = {}
        model_catalog.add_custom_model(cfg, "openrouter", "qwen/qwen3-coder:free", save_fn=lambda _c: None)

        fake_items = [
            {"id": "qwen/qwen3-coder:free", "name": "Qwen3 Coder Free", "desc": "Coding", "isFree": True, "contextLength": 128000, "installed": False},
            {"id": "deepseek/deepseek-v4:free", "name": "DeepSeek V4", "desc": "Reasoning", "isFree": True, "contextLength": 128000, "installed": False},
            {"id": "openai/gpt-5.2", "name": "GPT 5.2", "desc": "Paid flagship", "isFree": False, "contextLength": 200000, "installed": False},
        ]

        res_free = model_catalog.search_models("openrouter", query="", free_only=True, cfg=cfg, fetch_fn=lambda _p: fake_items)
        self.assertTrue(res_free["ok"])
        self.assertEqual(res_free["total"], 2)
        by_id = {m["id"]: m for m in res_free["models"]}
        self.assertTrue(by_id["qwen/qwen3-coder:free"]["isCustom"])
        self.assertTrue(by_id["qwen/qwen3-coder:free"]["alreadyInOrbi"])
        self.assertFalse(by_id["deepseek/deepseek-v4:free"]["alreadyInOrbi"])

        res_q = model_catalog.search_models("openrouter", query="deepseek", free_only=False, cfg=cfg, fetch_fn=lambda _p: fake_items)
        self.assertEqual([m["id"] for m in res_q["models"]], ["deepseek/deepseek-v4:free"])

    def test_desktop_host_model_catalog_routes(self) -> None:
        class _FakeEngine:
            def __init__(self) -> None:
                self._raw_emit = lambda _ev: None
                self.cfg: dict = {}
                self.state = "idle"
                self.busy = False
                self.queue: list = []

            def info(self) -> dict:
                return {"state": "idle", "busy": False, "mode": "gemini", "modes": [], "lang": "en"}

            def messages(self) -> list:
                return []

            def timers(self) -> list:
                return []

            def quick_items(self) -> list:
                return []

            def remote_status(self) -> dict:
                return {"running": False}

            def custom_models(self) -> dict:
                res = model_catalog.get_custom_models(self.cfg)
                return dict(res) if isinstance(res, dict) else {}

            def search_models(self, provider="gemini", query="", free_only=False, refresh=False) -> dict:
                sample = [
                    {"id": "gemini-4-hydrogen", "name": "Gemini 4 Hydrogen", "desc": "Free & paid", "isFree": True, "contextLength": 1048576, "installed": False},
                    {"id": "gemini-4-ultra-test", "name": "Gemini 4 Ultra Test", "desc": "New test", "isFree": False, "contextLength": 1048576, "installed": False},
                ]
                return model_catalog.search_models(provider, query, free_only=free_only, cfg=self.cfg, fetch_fn=lambda _p: sample)

            def add_custom_model(self, mode, mid, name="", desc="") -> dict:
                model_catalog.add_custom_model(self.cfg, mode, mid, name=name, desc=desc, save_fn=lambda _c: None)
                return self.custom_models()

            def remove_custom_model(self, mode, mid) -> dict:
                model_catalog.remove_custom_model(self.cfg, mode, mid, save_fn=lambda _c: None)
                return self.custom_models()

            def close(self) -> None:
                pass

        eng = _FakeEngine()
        srv = desktop_host.DesktopHostServer(eng, port=0)
        base = srv.start()
        try:
            def _req(method: str, path: str, body: dict | None = None) -> dict:
                data = json.dumps(body).encode("utf-8") if body is not None else None
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=data,
                    headers={"Authorization": f"Bearer {srv.token}", "Content-Type": "application/json"},
                    method=method,
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            search_res = _req("POST", "/desktop/models_search", {"provider": "gemini", "query": "ultra"})
            self.assertTrue(search_res["ok"])
            self.assertEqual([m["id"] for m in search_res["models"]], ["gemini-4-ultra-test"])

            add_res = _req("POST", "/desktop/models_add", {"mode": "gemini", "id": "gemini-4-ultra-test", "name": "Ultra Test"})
            self.assertTrue(add_res["ok"])
            self.assertEqual(add_res["customModels"]["gemini"][0]["id"], "gemini-4-ultra-test")

            snap = _req("GET", "/api/state")
            self.assertEqual(snap["customModels"]["gemini"][0]["id"], "gemini-4-ultra-test")

            rem_res = _req("POST", "/desktop/models_remove", {"mode": "gemini", "id": "gemini-4-ultra-test"})
            self.assertTrue(rem_res["ok"])
            self.assertNotIn("gemini", rem_res["customModels"])
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main()
