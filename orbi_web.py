"""Orbi's new window: the web UI (web/dist) inside WebView2, through pywebview (stage 2 of the WebView2 plan).

Try it next to the old window:  pip install pywebview   then run OrbiWeb.pyw
- The page calls Python with  window.pywebview.api.<method>(...)  (each call returns a Promise).
- Python sends events to the page with  window.__orbi.receive({...})  (see orbi_engine.py for the event list).
- The UI is edited in web/ (Vite + React). "npm run build" in web/ writes web/dist, which this window loads.
"""
import json
import os
import pathlib
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "orbi_web_log.txt")


def log(text: str) -> None:
    """Everything that goes wrong in the web window is written here (no console in a .pyw)."""
    try:
        from datetime import datetime
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except Exception:
        pass


def _hooks() -> None:
    import traceback

    def thread_hook(args):
        log("thread error: " + "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))

    def main_hook(kind, value, tb):
        log("error: " + "".join(traceback.format_exception(kind, value, tb)))

    threading.excepthook = thread_hook
    sys.excepthook = main_hook
DIST = os.path.join(HERE, "web", "dist", "index.html")


class Api:
    """Everything the page may call. Keep it thin: the work is in orbi_engine.Engine."""

    def __init__(self, engine, window_box=None):
        self._engine = engine
        self._window = window_box if window_box is not None else {}          # leading underscore: pywebview does not expose it to the page

    def log(self, text):
        """The page reports its own errors here."""
        log("page: " + str(text))
        return True

    def start(self):
        return self._engine.start()

    def info(self):
        return self._engine.info()

    def send(self, text, spoken=False):
        self._engine.send(text, bool(spoken))
        return True

    def stop(self):
        self._engine.stop()
        return True

    def new_chat(self):
        self._engine.new_chat()
        return True

    def list_chats(self, limit=50):
        return self._engine.list_chats(int(limit))

    def open_chat(self, chat_id):
        return self._engine.open_chat(chat_id)

    def delete_chat(self, chat_id):
        return self._engine.delete_chat(chat_id)

    def set_mode(self, mode):
        return self._engine.set_mode(mode)

    def set_model(self, mode, model_id):
        return self._engine.set_model(mode, model_id)

    def set_language(self, code):
        return self._engine.set_language(code)

    def set_muted(self, muted):
        self._engine.set_muted(bool(muted))
        return True

    def talk_start(self):
        self._engine.talk_start()
        return True

    def talk_stop(self):
        self._engine.talk_stop()
        return True

    def drop_draft(self):
        self._engine.drop_draft()
        return True

    # settings, keys, quick bar, usage, home
    def get_settings(self):
        return self._engine.get_settings()

    def set_setting(self, key, value):
        return self._engine.set_setting(key, value)

    def set_key(self, mode, value):
        return self._engine.set_key(mode, value)

    def capture_key(self):
        return self._engine.capture_key()

    def quick_items(self):
        return self._engine.quick_items()

    def save_quick_items(self, items):
        return self._engine.save_quick_items(items)

    def usage(self):
        return self._engine.usage()

    def home_lights(self):
        return self._engine.home_lights()

    def home_control(self, action, target="all", brightness=None):
        return self._engine.home_control(action, target, brightness)

    def timers(self):
        return self._engine.timers()

    # the window itself (always on top, compact size)
    def window(self, what, value=None):
        w = self._window.get("w")
        if w is None:
            return False
        if what == "on_top":
            w.on_top = bool(value)
        elif what == "size":
            w.resize(int(value[0]), int(value[1]))
        elif what == "minimize":
            w.minimize()
        return True

    def answer_confirm(self, cid, ok, add_trusted=False):
        self._engine.answer_confirm(cid, bool(ok), bool(add_trusted))
        return True


def _json_safe(obj):
    """Recursively turn datetime/date/Path/set values into plain JSON-safe primitives for pywebview."""
    import datetime as _dt
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, _dt.datetime):
        return obj.isoformat(timespec="seconds")
    if isinstance(obj, _dt.date):
        return obj.isoformat()
    if isinstance(obj, pathlib.Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    return str(obj)


def _logged(fn):
    import functools
    import traceback

    @functools.wraps(fn)
    def inner(*a, **k):
        try:
            return _json_safe(fn(*a, **k))
        except Exception:
            log(f"{fn.__name__} failed: {traceback.format_exc()}")
            raise
    return inner


for _name, _fn in list(vars(Api).items()):
    if callable(_fn) and not _name.startswith("_") and _name != "log":
        setattr(Api, _name, _logged(_fn))


def _missing(what: str) -> None:
    text = what
    print(text)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "Orbi", 0x30)
    except Exception:
        pass


def run() -> None:
    _hooks()
    log('start')
    try:
        import webview
    except ImportError:
        _missing("The new Orbi window needs pywebview.\n\nOpen a terminal and run:\n    pip install pywebview\n\n"
                 "The old window (Orbi.pyw) still works without it.")
        return
    if not os.path.exists(DIST):
        _missing("The web UI is not built yet (web/dist/index.html is missing).\n\n"
                 "In the orbi\\web folder run:\n    npm install\n    npm run build")
        return

    from orbi_engine import Engine

    window_box = {}
    ready = threading.Event()
    pending = []
    emit_lock = threading.Lock()

    def emit(event: dict) -> None:
        """Engine -> page. Called from any thread. Events before the page is ready wait in a list."""
        with emit_lock:
            w = window_box.get("w")
            if w is None or not ready.is_set():
                pending.append(event)
                return
        if event.get("type") == "quit":
            threading.Timer(1.0, w.destroy).start()
        try:
            payload = json.dumps(_json_safe(event), ensure_ascii=False)
            w.evaluate_js(f"window.__orbi && window.__orbi.receive({payload})")
        except Exception as e:
            log(f"emit failed: {e}")

    engine = Engine(emit)

    def pick_folder(title: str) -> str:
        w = window_box.get("w")
        if w is None:
            return ""
        try:
            got = w.create_file_dialog(webview.FOLDER_DIALOG, directory=os.path.expanduser("~"))
        except Exception:
            return ""
        return got[0] if got else ""

    engine.pick_folder = pick_folder

    # opened from disk as one self-contained file; "#orbi" tells the page it runs inside the Orbi window
    url = pathlib.Path(DIST).as_uri() + "#orbi"
    w = webview.create_window("Orbi", url, js_api=Api(engine, window_box), width=1120, height=780, min_size=(380, 540),
                              background_color="#0A0B0E", text_select=True)
    window_box["w"] = w

    def on_loaded():
        with emit_lock:
            ready.set()
            queued = list(pending)
            pending.clear()
        for ev in queued:
            emit(ev)

    closing = threading.Event()

    def on_closing():
        """The X button. Shut the engine down in a thread (it may wait on an AI process) and never block the window."""
        if closing.is_set():
            return
        closing.set()
        ready.clear()                      # no more evaluate_js into a closing page
        t = threading.Thread(target=lambda: engine.close(), daemon=True)
        t.start()
        t.join(3)
        log("closing")

    w.events.loaded += on_loaded
    w.events.closing += on_closing
    webview.start(gui="edgechromium" if os.name == "nt" else None, debug="--debug" in sys.argv,
                  private_mode=False, storage_path=os.path.join(HERE, "web", ".storage"))
    log('window closed')
    os._exit(0)


if __name__ == "__main__":
    run()
