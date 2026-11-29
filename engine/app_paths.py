"""Shared root directory paths for Orbi engine modules.

All Python engine modules live inside ``engine/``, while user data
(``config.json``, ``chats.json``, ``usage.json``, ``word_fixes.json``,
``memory.json``), agent folders (``antigravity/``, ``claude_pro/``,
``opencode/``, ``tradfri/``), ``web/dist``, ``icon.ico``, and the launchers
(``Orbi.exe``, ``Orbi.pyw``) live in the parent app root ``APP_DIR``.
"""
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent
APP_DIR = ENGINE_DIR.parent
