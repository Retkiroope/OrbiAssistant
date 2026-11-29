"""Shared setup for Orbi's tests: the orbi folder on the path, and nothing touches your real files
(chats.json, word_fixes.json, memory.json, config.json, HANDOFF.md) - every test uses a temp folder."""
import ctypes
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent.parent
ENGINE = HERE / "engine"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))
if str(HERE) not in sys.path:
    sys.path.insert(1, str(HERE))
if not hasattr(ctypes, "windll"):           # lets the tests run off Windows too (cloud checks)
    ctypes.windll = mock.MagicMock()


def temp_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="orbi_test_"))


def stub_hardware():
    """Microphone / speech packages aren't needed for the tests (and may be missing in the cloud)."""
    for name in ("pyaudio", "speech_recognition"):
        try:
            __import__(name)
        except Exception:
            sys.modules[name] = mock.MagicMock()


def _guard_real_config():
    """No test may ever write the real config.json (24 Nov 18:36: a test wiped it to 5 lines). Tests read a
    temp copy instead."""
    import shutil
    try:
        import core
    except Exception:
        return
    real = Path(core.CONFIG)
    if real.parent != HERE:
        return
    tmp = temp_dir() / "config.json"
    if real.exists():
        shutil.copy(real, tmp)
    else:
        tmp.write_text("{}", encoding="utf-8")
    core.CONFIG = tmp



def _guard_real_data():
    """Same for usage.json, chats.json, word_fixes.json, memory.json and watch_log.txt (24 Nov: a test run
    added fake OpenCode answers to the real usage.json). A test may still point them somewhere else itself."""
    import importlib
    d = temp_dir()
    for mod_name, attr, name in (("usage", "FILE", "usage.json"), ("chats", "FILE", "chats.json"),
                                 ("words", "FILE", "word_fixes.json"), ("skills", "MEMORY_FILE", "memory.json"),
                                 ("watch", "LOG", "watch_log.txt")):
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        if Path(getattr(mod, attr)).parent == HERE:
            setattr(mod, attr, d / name)


_guard_real_config()
_guard_real_data()
