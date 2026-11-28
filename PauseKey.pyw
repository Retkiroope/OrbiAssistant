# PauseKey.pyw - background helper for "Pause key opens Jarvis" (Jarvis ⋮ menu). No window.
# Pause/Break key (next to Scroll Lock) = start Jarvis minimized. All logic is in pause_key.py.
import os
import sys
import traceback

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

try:
    import pause_key
    pause_key.main()
except Exception:
    try:
        import pause_key
        pause_key.log("crashed: " + traceback.format_exc().strip().splitlines()[-1])
    except Exception:
        pass
