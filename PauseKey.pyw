# PauseKey.pyw - background helper for "Pause key opens Orbi". No window.
# Pause/Break key (next to Scroll Lock) = start Orbi minimized. All logic is in engine/pause_key.py.
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
ENGINE = os.path.join(ROOT, "engine")
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)

try:
    import pause_key
    pause_key.main()
except Exception:
    try:
        import pause_key
        pause_key.log("crashed: " + traceback.format_exc().strip().splitlines()[-1])
    except Exception:
        pass
