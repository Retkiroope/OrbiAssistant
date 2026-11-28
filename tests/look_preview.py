"""Orbi look preview (26 Nov): pictures of the Classic and the Modern look, side by side.

    python tests\\look_preview.py            -> pictures in tests\\look_preview\\ (compare_*.png = side by side)

Nothing is shown on screen, nothing is sent to an AI, your chats / config are not touched (same safety as the
tests: temp files). Each look runs in its own Python, because the colours are picked when Orbi starts.
To really USE a look: Settings > LOOK, then restart Orbi."""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "look_preview"


def shoot(look):
    sys.path.insert(0, str(HERE))
    from unittest import mock
    import _setup
    _setup.stub_hardware()
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import app as j
    import chats
    import words
    d = _setup.temp_dir()
    chats.FILE = d / "chats.json"
    words.FILE = d / "word_fixes.json"
    chats.FILE.write_text(json.dumps([{"id": "c1", "started": "2026-11-26T09:12:00", "title": "Clean up Downloads",
                                       "msgs": [{"role": "user", "text": "Can you tidy my Downloads folder?"},
                                                {"role": "jarvis", "text": "Done. I moved **42 files** into folders:\n"
                                                 "- Images (18)\n- Installers (9)\n- Documents (15)",
                                                 "model": "ag:gemini-4-hydrogen-medium"}]},
                                      {"id": "c2", "started": "2026-11-25T18:40:00", "title": "Game night playlist",
                                       "msgs": [{"role": "user", "text": "Play my game night playlist"},
                                                {"role": "jarvis", "text": "Playing it on Spotify.", "model": "pro:default"}]}]))
    patches = [mock.patch.object(j, "Recorder"), mock.patch.object(j.threading, "Thread")]
    for p in patches:
        p.start()
    j.Recorder.return_value.name = "Microphone (USB)"
    j.Recorder.return_value.level = 0.0
    j.save_config = lambda cfg: None
    import ui_settings
    ui_settings.save_config = lambda cfg: None
    w = j.JarvisWindow()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.cfg["reopen_last_chat"] = True
    w.resize(470, 760)
    w.show()
    w.chat.clear()
    w.chat.add("user", "What's taking space on my C drive?", save=False)
    w.chat.add("jarvis", "Your C drive has **38 GB** free. The biggest folders:\n\n"
               "1. Games - 212 GB\n2. Videos - 64 GB\n3. Downloads - 21 GB\n\n"
               "Want me to find old installers you can delete?", "ag:gemini-4-hydrogen-medium", save=False)
    w.chat.add("note", "Old chat reopened - the AI remembers it, just keep typing.", save=False)
    w.chat.add("user", "Yes please", save=False)
    for ev in ({"type": "start", "desc": "List big files in Downloads", "cmd": "Get-ChildItem $HOME\\Downloads -File"},
               {"type": "done", "duration": 0.4},
               {"type": "start", "desc": "Check installer dates", "cmd": "Get-Item *.exe | Select Name, LastWriteTime"}):
        w.activity_drawer.handle_event(ev)
    w._set_state("thinking", "Check installer dates")

    def grab(name):
        for _ in range(30):         # let the slide animations finish
            app.processEvents()
            import time
            time.sleep(0.02)
        w.grab().save(str(OUT / f"{look}_{name}.png"))

    grab("main")
    w._open_settings()
    grab("settings")
    w._open_steps()
    grab("steps")
    w._open_chats()
    grab("chats")
    w.side.close_panel()
    grab("closed")
    w.resize(1700, 900)             # a big window: Modern keeps the content centred
    grab("big")
    for p in patches:
        p.stop()


def compare():
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    for name in ("main", "settings", "steps", "chats", "big"):
        a, b = QImage(str(OUT / f"classic_{name}.png")), QImage(str(OUT / f"modern_{name}.png"))
        if a.isNull() or b.isNull():
            continue
        gap, top = 24, 40
        img = QImage(a.width() + b.width() + gap * 3, max(a.height(), b.height()) + top + gap, QImage.Format_RGB32)
        img.fill(QColor("#08090b"))
        p = QPainter(img)
        f = QFont("Segoe UI")
        f.setPixelSize(16)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#b6ff00"))
        p.drawText(gap, 27, "CLASSIC (old)")
        p.drawText(gap * 2 + a.width(), 27, "MODERN (new)")
        p.drawImage(gap, top, a)
        p.drawImage(gap * 2 + a.width(), top, b)
        p.end()
        img.save(str(OUT / f"compare_{name}.png"))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("classic", "modern"):
        os.environ["ORBI_LOOK"] = sys.argv[1]
        shoot(sys.argv[1])
    else:
        OUT.mkdir(exist_ok=True)
        for look in ("classic", "modern"):
            subprocess.run([sys.executable, __file__, look], check=True, env=dict(os.environ, ORBI_LOOK=look))
        compare()
        print("Pictures:", OUT)
