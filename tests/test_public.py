# The public Orbi (PUBLIC_EDITION.txt): Free / All models switch, shell off by default, no project / AHK
# tools. The normal Orbi never changes. Runs the copy in a separate Python.
import shutil
import subprocess
import sys
import unittest

import _setup

SHARED_CHECK = r"""
import sys, json, os
sys.path.insert(0, os.path.abspath("engine"))
sys.path.insert(1, ".")
import ctypes
from unittest import mock
if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()
import edition, core, skills, brain_antigravity as ba, brain_claude_pro as bp, brain_opencode as bo, brain_gemini as bg
assert edition.SHARED and edition.SIMPLE
cfg = core.load_config()
# "Free models" (default): Antigravity + OpenCode + Gemini + OpenRouter (free API keys), a saved paid AI falls back to Antigravity
assert edition.free_only() and edition.FREE, cfg
assert cfg["brain"] == "antigravity", cfg["brain"]
assert set(core.allowed_modes()) == {"antigravity", "opencode", "gemini", "openrouter"}, core.allowed_modes()
assert not any(c.startswith("pro:") for c, _ in core.fallback_choices())
assert not ba.is_paid_plan(cfg)                                         # free models only
cfg["startup_brain"] = "claude_pro"                                     # a paid startup AI is ignored on Free models
assert core.Assistant(cfg).mode == "antigravity"
cfg.pop("startup_brain")
# shell OFF by default, in every AI
assert not edition.shell_on()
s = json.loads(ba.settings_json())["permissions"]
assert "command(*)" in s["deny"] and "command(*)" not in s["allow"], s  # Antigravity: no shell
assert json.loads(bo.run_env()["OPENCODE_CONFIG_CONTENT"])["permission"]["bash"] == "deny"   # OpenCode: no shell
assert "NO shell" in edition.rules()
# "All models": every AI
cfg["model_set"] = "all"
assert not edition.free_only() and not edition.FREE
assert set(core.allowed_modes()) >= {"antigravity", "claude_pro", "claude", "gemini", "openrouter", "opencode"}
assert ba.is_paid_plan(cfg)
# shell switched ON in Settings
cfg["shell_access"] = True
assert edition.shell_on()
s = json.loads(ba.settings_json())["permissions"]
assert "command(*)" in s["deny"], s          # own shell off: Orbi's run_command asks first (26 Nov)
assert json.loads(bo.run_env("m")["OPENCODE_CONFIG_CONTENT"])["permission"]["bash"] == "deny"
import orbi_mcp, orbi_shell
orbi_shell.register(orbi_mcp.EXTRA, edition.shell_on())
assert "run_command" in orbi_mcp.EXTRA
assert "NO shell" not in edition.rules() and "NO shell" in bg.project_prompt({}, [])   # Gemini API never has a shell
# same as before: no projects, Documents only, own names, own keys
assert "run_ahk_script" not in skills.TOOLS
assert bp.project_folders({}) == [edition.documents()]                  # Documents always
import tempfile
extra = tempfile.mkdtemp()                                              # + folders added in Settings
assert bp.project_folders({"project_folders": [extra, "/no/such/dir"]}) == [edition.documents(), __import__("pathlib").Path(extra)]
assert extra in edition.rules({"project_folders": [extra]})
assert extra in bg.project_prompt({"project_folders": [extra]}, [])
assert "HANDOFF" not in bg.project_prompt({}, [edition.documents()])
assert str(edition.documents()) in edition.rules()
assert "Antigravity" in core.error_reason("Antigravity", RuntimeError("Antigravity: You are not logged into Antigravity."))
import startup, pause_key
assert edition.NAME == "Orbi" and startup.NAME == "Orbi (public).lnk" and edition.APP_ID == "Orbi.Public"
assert "Orbi.Public." in pause_key.MUTEX and "Orbi.Public." in pause_key.ORBI_MUTEX and pause_key.LINK == "Orbi (public) Pause key.lnk"
import orbi_engine
assert orbi_engine.Engine(lambda e: None, cfg=cfg).get_settings()["shared_edition"] is True
import keystore
assert keystore.PREFIX == "Orbi.Public/", keystore.PREFIX            # never the full Orbi's keys
os.environ["ANTHROPIC_API_KEY"] = "from-the-system"
assert core.api_key("claude") != "from-the-system"                    # no system-wide key either
print("SHARED OK")
"""


def _copy(marker: str, config: str):
    top = _setup.temp_dir()
    if (_setup.HERE.parent / "shared").is_dir():
        shutil.copytree(_setup.HERE.parent / "shared", top / "shared")     # optional look
    d = top / "jarvis"
    d.mkdir()
    (d / "engine").mkdir()
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_public", _setup.HERE / "public" / "build_public.py")
    bf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bf)
    for f in (_setup.HERE / "engine").glob("*.py"):
        if f.name not in bf.SKIP_CODE:             # like the real build: no TV / lights / Home / phone files
            shutil.copy2(f, d / "engine" / f.name)
    (d / marker).write_text("x", encoding="utf-8")
    (d / "config.json").write_text(config, encoding="utf-8")
    return d


class FreeEdition(unittest.TestCase):
    def test_normal_jarvis_is_not_free(self):
        import edition
        import core
        self.assertFalse(edition.FREE)
        self.assertFalse(edition.SHARED)
        self.assertTrue(edition.shell_on({"shell_access": False}))      # the user's own Orbi: shell always on
        self.assertFalse(edition.free_only({}))                          # own Orbi: All models by default
        self.assertTrue(edition.free_only({"model_set": "free"}))       # ...but it has the switch too (25 Nov)
        self.assertEqual(set(core.allowed_modes({"model_set": "free"})), {"antigravity", "opencode", "gemini", "openrouter"})  # Gemini: free key
        self.assertIn("claude_pro", core.allowed_modes({}))
        import startup
        import pause_key
        self.assertEqual(startup.NAME, "Orbi.lnk")                        # full Orbi names
        self.assertEqual(pause_key.ORBI_MUTEX, "Local\\Orbi.App.Running")

    def test_shared_copy(self):
        d = _copy("PUBLIC_EDITION.txt", '{"brain": "claude_pro"}')
        r = subprocess.run([sys.executable, "-c", SHARED_CHECK], cwd=d, capture_output=True, text=True, timeout=120)
        self.assertIn("SHARED OK", r.stdout, r.stderr[-1500:])

    def test_old_markers_are_shared_too(self):
        for marker in ("SHARED_EDITION.txt", "FREE_EDITION.txt", "PLUS_EDITION.txt"):     # update over an older package
            d = _copy(marker, "{}")
            r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'engine'); import edition; print(edition.SHARED, edition.NAME)"],
                               cwd=d, capture_output=True, text=True, timeout=60)
            self.assertIn("True Orbi", r.stdout, r.stderr[-800:])

    def test_full_jarvis_keeps_shell(self):
        import brain_claude_pro
        import edition
        self.assertFalse(edition.SIMPLE)
        self.assertIn("Bash", brain_claude_pro.SHELL_TOOLS)
        import keystore
        self.assertEqual(keystore.PREFIX, "Orbi/")                     # the user's own Orbi keys

    def test_build_secret_check(self):
        sys.path.insert(0, str(_setup.HERE / "public"))
        import build_public as build_free
        d = _setup.temp_dir()
        (d / "a.py").write_text('KEY = "sk-ant-api03-abcdefghijklmnop"\nhint = "sk-ant-..."\n', encoding="utf-8")
        (d / ".env").write_text("x", encoding="utf-8")
        (d / "chats.json").write_text("[]", encoding="utf-8")
        bad = build_free.check_private(d)
        self.assertEqual(len(bad), 3, bad)              # the real-looking key, .env and chats.json (not the hint)

    def test_build_has_uninstall(self):
        sys.path.insert(0, str(_setup.HERE / "public"))
        import build_public as build_free
        for mac, top, script in ((False, "Uninstall-Orbi.bat", "uninstall.ps1"),
                                 (True, "Uninstall-Orbi.command", "uninstall_mac.sh")):
            out = _setup.temp_dir()
            build_free.copy_installer(out, mac)
            self.assertTrue((out / top).is_file(), top)
            self.assertTrue((out / "files" / "installer" / script).is_file(), script)
            guide = (out / "GUIDE.html").read_text(encoding="utf-8")
            self.assertIn("Uninstall Jarvis", guide)
            self.assertNotIn("Jarvis Free", guide)


if __name__ == "__main__":
    unittest.main()
