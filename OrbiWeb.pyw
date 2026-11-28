"""Start Orbi with the new web window (WebView2). The old window is still Orbi.pyw.
Needs:  pip install pywebview   (once). Run with --debug to get the browser dev tools (right click > Inspect)."""
import os
import sys
import traceback

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import edition

try:
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(edition.APP_ID)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateMutexW.restype = ctypes.c_void_p
    _mutex = _k32.CreateMutexW(None, False, f"Local\\{edition.TAG}.App.Running")
    if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS: the old or new Orbi window is open
        ctypes.windll.user32.MessageBoxW(None, "Orbi is already running.\nClose it first, then start the new window.",
                                         "Orbi", 0x40)
        sys.exit(0)
except SystemExit:
    raise
except Exception:
    pass

try:
    from orbi_web import run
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
