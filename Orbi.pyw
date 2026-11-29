"""Start Orbi (WebView2 desktop app).

Needs:  pip install pywebview   (once).
Run with --debug to enable WebView2 dev tools (right-click -> Inspect).
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
ENGINE = os.path.join(ROOT, "engine")
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)
if ROOT not in sys.path:
    sys.path.insert(1, ROOT)

# macOS uv/standalone Python builds often lack default CA certs for urllib/ssl.
if not os.path.isfile(os.environ.get("SSL_CERT_FILE", "")):
    try:
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()
    except Exception:
        if os.path.isfile("/etc/ssl/cert.pem"):
            os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"

import edition

try:
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(edition.APP_ID)
        _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        _k32.CreateMutexW.restype = ctypes.c_void_p
        _mutex = _k32.CreateMutexW(None, False, f"Local\\{edition.TAG}.App.Running")
        if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS: Orbi is already open
            ctypes.windll.user32.MessageBoxW(None, "Orbi is already running.", "Orbi", 0x40)
            sys.exit(0)
    elif sys.platform == "darwin":
        import fcntl
        _lock_fh = open(f"/tmp/{edition.TAG}.App.Running.lock", "w", encoding="utf-8")
        try:
            fcntl.flock(_lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            import subprocess
            subprocess.run(["osascript", "-e", 'display alert "Orbi" message "Orbi is already running."'], check=False)
            sys.exit(0)
except SystemExit:
    raise
except Exception:
    pass

try:
    from orbi_web import run
    run()
except Exception:
    with open(os.path.join(ROOT, "error.txt"), "w", encoding="utf-8") as f:
        traceback.print_exc(file=f)
    if sys.stderr is not None:
        traceback.print_exc()
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "Orbi crashed.\nDetails were saved to error.txt.", "Orbi", 0x10)
        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["osascript", "-e", 'display alert "Orbi" message "Orbi crashed. Details were saved to error.txt."'], check=False)
    except Exception:
        pass
