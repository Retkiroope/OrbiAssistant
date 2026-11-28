"""Orbi's new window: the web UI (web/dist) inside WebView2, through pywebview (stage 2 of the WebView2 plan).

Try it next to the old window:  pip install pywebview   then run OrbiWeb.pyw
- The page calls Python with  window.pywebview.api.<method>(...)  (each call returns a Promise).
- Python sends events to the page with  window.__orbi.receive({...})  (see orbi_engine.py for the event list).
- The UI is edited in web/ (Vite + React). "npm run build" in web/ writes web/dist, which this window loads.
"""
import faulthandler
import json
import os
import pathlib
import queue
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "orbi_web_log.txt")
CRASH_LOG = os.path.join(HERE, "orbi_web_crash.log")
_CRASH_FH = None


def log(text: str) -> None:
    """Everything that goes wrong in the web window is written here (no console in a .pyw)."""
    try:
        from datetime import datetime
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except Exception:
        pass


def _hooks() -> None:
    global _CRASH_FH
    import traceback

    try:
        _CRASH_FH = open(CRASH_LOG, "a", encoding="utf-8")
        faulthandler.enable(file=_CRASH_FH, all_threads=True)
    except Exception:
        pass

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

    def send(self, text, spoken=False, ephemeral=False):
        self._engine.send(text, bool(spoken), ephemeral=bool(ephemeral))
        return True

    def remove_queued(self, index):
        return self._engine.remove_queued(index)

    def save_popup_chat(self):
        return self._engine.save_popup_chat()

    def discard_popup_chat(self):
        return self._engine.discard_popup_chat()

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

    def cancel_timer(self, label=""):
        return self._engine.cancel_timer(label)

    def speak_text(self, text):
        return self._engine.speak_text(text)

    def test_voice(self):
        return self._engine.test_voice()

    def open_url(self, url):
        return self._engine.open_url(url)

    # the window itself (always on top, separate floating popup window, open main, dismiss popup, size, minimize)
    def window(self, what, value=None):
        w = self._window.get("w")
        if w is None:
            return False
        try:
            if what == "on_top":
                w.on_top = bool(value)
            elif what == "size":
                w.resize(int(value[0]), int(value[1]))
            elif what == "minimize":
                w.minimize()
            elif what == "dismiss_popup":
                fn = self._window.get("hide_popup")
                if callable(fn):
                    fn(dismiss=True)
            elif what == "open_main":
                fn = self._window.get("open_main")
                if callable(fn):
                    fn()
            elif what == "show_popup":
                fn = self._window.get("show_popup")
                if callable(fn):
                    fn(user_initiated=True)
            elif what == "compact":
                want = bool(value)
                fn = self._window.get("show_popup" if want else "open_main")
                if callable(fn):
                    fn(user_initiated=True) if want else fn()
        except Exception as e:
            log(f"window({what}) failed: {e}")
            return False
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


def _work_area_bottom_right(width: int, height: int) -> tuple[int, int] | None:
    """Compute bottom-right coordinates above the Windows taskbar using a private WinDLL with explicit argtypes."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SystemParametersInfoW.argtypes = [
            wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT,
        ]
        user32.SystemParametersInfoW.restype = wintypes.BOOL
        rect = wintypes.RECT()
        if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            tx = max(rect.left + 16, rect.right - int(width) - 20)
            ty = max(rect.top + 16, rect.bottom - int(height) - 20)
            return int(tx), int(ty)
    except Exception:
        pass
    return None


def run() -> None:
    _hooks()
    log("start")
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

    POPUP_W, POPUP_H = 440, 380
    MAIN_TITLE = "Orbi"
    POPUP_TITLE = "Orbi Quick Popup"

    window_box = {
        "is_minimized": False,
        "popup_visible": False,
        "dismissed": False,
        "popup_placed": False,
    }
    ready_main = threading.Event()
    ready_popup = threading.Event()
    closing = threading.Event()
    emit_queue: queue.Queue = queue.Queue()
    popup_lock = threading.Lock()

    icon_path = os.path.join(HERE, "icon.ico")
    _icon_handles: list = []

    def _style_windows(target_title: str | None = None) -> None:
        """Apply icon.ico (async PostMessageW), dark titlebar, and Win11 native rounded corners
        STRICTLY to our own visible Orbi top-level windows (never touching hidden WebView2/COM windows)."""
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x0010
            LR_DEFAULTSIZE = 0x0040
            WM_SETICON = 0x0080
            ICON_SMALL = 0
            ICON_BIG = 1

            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                ctypes.c_int, ctypes.c_int, wintypes.UINT,
            ]
            user32.LoadImageW.restype = wintypes.HANDLE

            user32.PostMessageW.argtypes = [
                wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_void_p,
            ]
            user32.PostMessageW.restype = wintypes.BOOL

            user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            user32.GetWindowThreadProcessId.restype = wintypes.DWORD
            user32.IsWindowVisible.argtypes = [wintypes.HWND]
            user32.IsWindowVisible.restype = wintypes.BOOL
            user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            user32.GetWindowTextW.restype = ctypes.c_int

            if not _icon_handles and os.path.exists(icon_path):
                h_small = user32.LoadImageW(None, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
                h_big = user32.LoadImageW(None, icon_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE) or \
                    user32.LoadImageW(None, icon_path, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE)
                _icon_handles.extend([h_small, h_big])
            h_small = _icon_handles[0] if len(_icon_handles) > 0 else None
            h_big = _icon_handles[1] if len(_icon_handles) > 1 else None

            pid = kernel32.GetCurrentProcessId()
            matches: list[tuple[int, str]] = []
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            buf = ctypes.create_unicode_buffer(128)
            wanted = {target_title} if target_title else {MAIN_TITLE, POPUP_TITLE}

            def _enum_cb(hwnd, _lparam):
                win_pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(win_pid))
                if win_pid.value == pid and user32.IsWindowVisible(hwnd):
                    user32.GetWindowTextW(hwnd, buf, 128)
                    title = buf.value
                    if title in wanted:
                        matches.append((hwnd, title))
                return True

            user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)

            dwmapi = None
            try:
                dwmapi = ctypes.WinDLL("dwmapi")
                dwmapi.DwmSetWindowAttribute.argtypes = [
                    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                ]
                dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
            except Exception:
                dwmapi = None

            dark = ctypes.c_int(1)
            round_pref = ctypes.c_int(2)  # DWMWCP_ROUND (Windows 11 crisp native rounded corners + shadow)
            for hwnd, title in matches:
                if title == MAIN_TITLE:
                    if h_small:
                        user32.PostMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
                    if h_big:
                        user32.PostMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
                if dwmapi is not None:
                    for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
                        try:
                            dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
                        except Exception:
                            pass
                    if title == POPUP_TITLE:
                        try:
                            dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(round_pref), ctypes.sizeof(round_pref))
                        except Exception:
                            pass
        except Exception as e:
            log(f"style windows failed: {e}")

    def _show_popup(user_initiated: bool = False) -> None:
        pw = window_box.get("pw")
        if pw is None or closing.is_set():
            return
        with popup_lock:
            if closing.is_set():
                return
            try:
                if user_initiated:
                    window_box["dismissed"] = False
                if not window_box.get("popup_placed"):
                    pos = _work_area_bottom_right(POPUP_W, POPUP_H)
                    if pos is not None:
                        try:
                            pw.move(pos[0], pos[1])
                        except Exception:
                            pass
                    window_box["popup_placed"] = True
                if not window_box.get("popup_visible"):
                    window_box["popup_visible"] = True
                    pw.show()
                    try:
                        pw.on_top = True
                    except Exception:
                        pass
                    threading.Timer(0.12, lambda: _style_windows(POPUP_TITLE)).start()
                    log("popup_show")
            except Exception as e:
                log(f"show_popup failed: {e}")

    def _hide_popup(dismiss: bool = False) -> None:
        pw = window_box.get("pw")
        if pw is None or closing.is_set():
            return
        with popup_lock:
            try:
                if dismiss:
                    window_box["dismissed"] = True
                if window_box.get("popup_visible"):
                    window_box["popup_visible"] = False
                    pw.hide()
                    log("popup_hide" + (" (dismissed)" if dismiss else ""))
            except Exception as e:
                log(f"hide_popup failed: {e}")

    def _open_main() -> None:
        w = window_box.get("w")
        if w is None or closing.is_set():
            return
        _hide_popup(dismiss=False)
        window_box["dismissed"] = False
        window_box["is_minimized"] = False
        try:
            w.restore()
        except Exception:
            pass
        try:
            w.show()
        except Exception:
            pass
        log("open_main")

    window_box["show_popup"] = _show_popup
    window_box["hide_popup"] = _hide_popup
    window_box["open_main"] = _open_main

    def _push_js(target, payload: str, label: str) -> None:
        try:
            target.evaluate_js(
                f"try{{window.__orbi&&(window.__orbi.receiveBatch"
                f"?window.__orbi.receiveBatch({payload})"
                f":{payload}.forEach(window.__orbi.receive))}}catch(e){{}}void 0;"
            )
        except Exception as e:
            log(f"emit({label}) failed: {e}")

    def _emit_pump() -> None:
        """Single serialized emitter thread: prevents concurrent WebView2 evaluate_js crashes on Windows."""
        while not closing.is_set():
            if not ready_main.is_set() and not ready_popup.is_set():
                ready_main.wait(0.2)
                continue
            try:
                first = emit_queue.get(timeout=0.25)
            except queue.Empty:
                continue
            if first is None or closing.is_set():
                break
            batch = [first]
            while len(batch) < 32:
                try:
                    nxt = emit_queue.get_nowait()
                    if nxt is None:
                        closing.set()
                        break
                    batch.append(nxt)
                except queue.Empty:
                    break
            if closing.is_set():
                break
            try:
                payload = json.dumps(_json_safe(batch), ensure_ascii=True)
            except Exception as e:
                log(f"emit json failed: {e}")
                continue
            w = window_box.get("w")
            if w is not None and ready_main.is_set() and not closing.is_set():
                _push_js(w, payload, "main")
            pw = window_box.get("pw")
            if pw is not None and ready_popup.is_set() and not closing.is_set():
                _push_js(pw, payload, "popup")

    threading.Thread(target=_emit_pump, daemon=True, name="web-emit-pump").start()

    def _maybe_show_background_popup(event: dict) -> None:
        """Auto-open the separate floating popup on background activity when main app is minimized, unless dismissed."""
        if closing.is_set():
            return
        etype = event.get("type")
        if etype == "state":
            st = event.get("state")
            if st == "listening":
                # Explicit new voice wake/hotkey resets a previous dismissal
                window_box["dismissed"] = False
            active_bg = st in ("listening", "thinking", "speaking")
        elif etype == "confirm":
            active_bg = True
        else:
            return
        if not active_bg:
            return
        if window_box.get("dismissed") or window_box.get("popup_visible"):
            return
        if not window_box.get("is_minimized"):
            return
        if not bool(engine.cfg.get("popup_on_background", True)):
            return
        threading.Thread(target=_show_popup, args=(False,), daemon=True, name="popup-show").start()

    def emit(event: dict) -> None:
        """Engine -> windows. Thread-safe non-blocking enqueue for the single serialized emitter thread."""
        if closing.is_set():
            return
        if event.get("type") == "quit":
            w = window_box.get("w")
            if w is not None:
                threading.Timer(1.0, w.destroy).start()
        try:
            _maybe_show_background_popup(event)
        except Exception:
            pass
        emit_queue.put(_json_safe(event))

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

    # Two independent windows:
    # 1) Main desktop window (#orbi) — never mutated/shrunk into a popup
    # 2) Separate frameless floating popup window (#orbi-popup) — always on top, shown only when needed
    base_uri = pathlib.Path(DIST).as_uri()
    main_url = base_uri + "#orbi"
    popup_url = base_uri + "#orbi-popup"

    api_main = Api(engine, window_box)
    api_popup = Api(engine, window_box)

    w = webview.create_window(
        MAIN_TITLE,
        main_url,
        js_api=api_main,
        width=1120,
        height=780,
        min_size=(640, 480),
        background_color="#0A0B0E",
        text_select=True,
    )

    popup_pos = _work_area_bottom_right(POPUP_W, POPUP_H)
    popup_kwargs = dict(
        js_api=api_popup,
        width=POPUP_W,
        height=POPUP_H,
        resizable=False,
        frameless=True,
        easy_drag=False,
        on_top=True,
        hidden=True,
        background_color="#0A0B0E",
        text_select=True,
    )
    if popup_pos is not None:
        popup_kwargs["x"] = popup_pos[0]
        popup_kwargs["y"] = popup_pos[1]
        window_box["popup_placed"] = True

    pw = webview.create_window(POPUP_TITLE, popup_url, **popup_kwargs)
    window_box["w"] = w
    window_box["pw"] = pw

    def on_main_shown():
        _style_windows(MAIN_TITLE)
        threading.Timer(0.25, lambda: _style_windows(MAIN_TITLE)).start()

    def on_main_loaded():
        _style_windows(MAIN_TITLE)
        ready_main.set()
        log("main_loaded")
        if engine.cfg.get("start_minimized", False):
            window_box["is_minimized"] = True
            threading.Timer(0.25, lambda: w.minimize()).start()
            if engine.cfg.get("popup_when_minimized", False):
                threading.Timer(0.45, lambda: _show_popup(False)).start()

    def on_popup_loaded():
        ready_popup.set()
        log("popup_loaded")

    def on_main_minimized():
        if closing.is_set():
            return
        window_box["is_minimized"] = True
        if window_box.get("dismissed"):
            return
        if engine.cfg.get("popup_when_minimized", False) and not window_box.get("popup_visible"):
            threading.Thread(target=_show_popup, args=(False,), daemon=True, name="popup-min").start()

    def on_main_restored():
        if closing.is_set():
            return
        window_box["is_minimized"] = False
        window_box["dismissed"] = False
        if window_box.get("popup_visible"):
            threading.Thread(target=_hide_popup, args=(False,), daemon=True, name="popup-hide").start()

    def on_popup_closing():
        """Never destroy the separate popup while the main app is alive — just hide it and mark dismissed."""
        if not closing.is_set():
            _hide_popup(dismiss=True)
            return False

    def on_main_closing():
        """The main window X button: shut engine down cleanly and tear down the popup window too."""
        if closing.is_set():
            return
        closing.set()
        ready_main.clear()
        ready_popup.clear()
        emit_queue.put(None)
        try:
            pw.destroy()
        except Exception:
            pass
        t = threading.Thread(target=lambda: engine.close(), daemon=True)
        t.start()
        t.join(3)
        log("closing")

    if hasattr(w.events, "shown"):
        w.events.shown += on_main_shown
    if hasattr(w.events, "minimized"):
        w.events.minimized += on_main_minimized
    if hasattr(w.events, "restored"):
        w.events.restored += on_main_restored
    w.events.loaded += on_main_loaded
    w.events.closing += on_main_closing

    pw.events.loaded += on_popup_loaded
    pw.events.closing += on_popup_closing

    start_kwargs = dict(
        gui="edgechromium" if os.name == "nt" else None,
        debug="--debug" in sys.argv,
        private_mode=False,
        storage_path=os.path.join(HERE, "web", ".storage"),
    )
    try:
        import inspect
        if os.path.exists(icon_path) and "icon" in inspect.signature(webview.start).parameters:
            start_kwargs["icon"] = icon_path
    except Exception:
        pass

    webview.start(**start_kwargs)
    log("window closed")
    os._exit(0)


if __name__ == "__main__":
    run()
