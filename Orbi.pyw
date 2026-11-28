import os
import sys
import traceback

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import edition       # full or free edition: different Windows names, so both can be installed

try:
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(edition.APP_ID)
    # held while Jarvis runs: Game Multitool's Jarvis card checks it to show RUNNING
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateMutexW.restype = ctypes.c_void_p
    _mutex = _k32.CreateMutexW(None, False, f"Local\\{edition.TAG}.App.Running")
except Exception:
    pass

try:
    from app import run
    run()
except Exception:
    with open("error.txt", "w", encoding="utf-8") as f:
        traceback.print_exc(file=f)
    if sys.stderr is not None:
        traceback.print_exc()
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "Orbi crashed.\nDetails were saved to error.txt.", "Orbi", 0x10)
    except Exception:
        pass
