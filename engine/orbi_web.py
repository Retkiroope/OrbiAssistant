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

from app_paths import APP_DIR

HERE = str(APP_DIR)
LOG = os.path.join(HERE, "orbi_web_log.txt")
CRASH_LOG = os.path.join(HERE, "orbi_web_crash.log")
_CRASH_FH = None
DIST = os.path.join(HERE, "web", "dist", "index.html")


def _wants_minimized() -> bool:
    if "--minimized" in sys.argv:
        return True
    try:
        cfg_p = os.path.join(HERE, "config.json")
        if os.path.exists(cfg_p):
            with open(cfg_p, "r", encoding="utf-8") as f:
                return bool(json.load(f).get("start_minimized", False))
    except Exception:
        pass
    return False


def _start_native_splash():
    """Instant native GDI+ splash card (<50ms) shown BEFORE Engine & WebView2 boot."""
    if os.name != "nt":
        return lambda: None
    box = {"form": None, "closed": False}
    lock = threading.Lock()

    def _run_splash():
        try:
            import ctypes
            from ctypes import wintypes
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Drawing")
            import System.Windows.Forms as WinForms
            import System.Drawing as Drawing
            import System.Drawing.Drawing2D as Drawing2D

            user32 = ctypes.WinDLL("user32")
            gdi32 = ctypes.WinDLL("gdi32")
            try:
                user32.SetProcessDPIAware()
            except Exception:
                pass
            dc = user32.GetDC(0)
            dpi = gdi32.GetDeviceCaps(dc, 88) if dc else 96
            if dc:
                user32.ReleaseDC(0, dc)
            scale = max(1.0, (dpi or 96) / 96.0)
            w_px, h_px = int(300 * scale), int(176 * scale)

            class _SplashForm(WinForms.Form):
                pass

            form = _SplashForm()
            form.FormBorderStyle = getattr(WinForms.FormBorderStyle, "None")
            form.StartPosition = WinForms.FormStartPosition.Manual
            form.ShowInTaskbar = False
            form.TopMost = True
            form.BackColor = Drawing.Color.FromArgb(14, 16, 21)
            form.Size = Drawing.Size(w_px, h_px)
            # Enable DoubleBuffered protected property to prevent flicker
            try:
                prop = form.GetType().GetProperty(
                    "DoubleBuffered",
                    __import__("System.Reflection", fromlist=["BindingFlags"]).BindingFlags.Instance
                    | __import__("System.Reflection", fromlist=["BindingFlags"]).BindingFlags.NonPublic,
                )
                if prop is not None:
                    prop.SetValue(form, True, None)
            except Exception:
                pass

            rect = wintypes.RECT()
            if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                cx = rect.left + (rect.right - rect.left - w_px) // 2
                cy = rect.top + (rect.bottom - rect.top - h_px) // 2
                form.Location = Drawing.Point(int(cx), int(cy))

            # Prebuild fonts & layout once (static splash — zero timer / zero GIL lag during boot)
            title_font = Drawing.Font("Segoe UI", float(14.5), Drawing.FontStyle.Bold)
            msg_font = Drawing.Font("Segoe UI", float(9.5), Drawing.FontStyle.Regular)
            sf = Drawing.StringFormat()
            sf.Alignment = Drawing.StringAlignment.Center
            sf.LineAlignment = Drawing.StringAlignment.Center

            def _on_handle_created(_s, _e):
                try:
                    hwnd = int(form.Handle.ToInt64())
                    build = getattr(sys.getwindowsversion(), "build", 0)
                    dwmapi = ctypes.WinDLL("dwmapi")
                    dark = ctypes.c_int(1)
                    dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
                    if build >= 22000:
                        pref = ctypes.c_int(2)          # DWMWCP_ROUND: crisp GPU-antialiased corners
                        dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
                        border = ctypes.c_uint32(0x0040312B)  # #2B3140 in BGR COLORREF
                        dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))
                except Exception:
                    pass

            def _on_paint(_s, e):
                g = e.Graphics
                g.SmoothingMode = Drawing2D.SmoothingMode.AntiAlias
                g.TextRenderingHint = Drawing.Text.TextRenderingHint.ClearTypeGridFit
                g.Clear(Drawing.Color.FromArgb(14, 16, 21))

                # Crisp static glowing Orbi orb (matches app icon & main OrbiOrb)
                cx = w_px * 0.5
                cy = 60.0 * scale
                orb_r = 22.0 * scale

                for mult, alpha in ((1.9, 18), (1.45, 36)):
                    hr = orb_r * mult
                    br = Drawing.SolidBrush(Drawing.Color.FromArgb(alpha, 184, 255, 0))
                    g.FillEllipse(br, float(cx - hr), float(cy - hr), float(hr * 2), float(hr * 2))
                    br.Dispose()

                # Outer lime ring
                pen_ring = Drawing.Pen(Drawing.Color.FromArgb(235, 184, 255, 0), float(2.6 * scale))
                g.DrawEllipse(pen_ring, float(cx - orb_r), float(cy - orb_r), float(orb_r * 2), float(orb_r * 2))
                pen_ring.Dispose()

                # Luminous lime core inside dark ring gap (layered brushes — 100% pythonnet-safe)
                core_r = orb_r * 0.64
                for mult, rgba in (
                    (1.0, (255, 142, 218, 0)),
                    (0.84, (255, 184, 255, 0)),
                    (0.56, (255, 226, 255, 130)),
                ):
                    cr = core_r * mult
                    off = core_r * (1.0 - mult) * 0.28
                    br = Drawing.SolidBrush(Drawing.Color.FromArgb(*rgba))
                    g.FillEllipse(br, float(cx - cr - off), float(cy - cr - off), float(cr * 2), float(cr * 2))
                    br.Dispose()

                # ORBI title + subtitle
                br_txt = Drawing.SolidBrush(Drawing.Color.FromArgb(241, 243, 247))
                g.DrawString("ORBI", title_font, br_txt, Drawing.RectangleF(0.0, float(102 * scale), float(w_px), float(26 * scale)), sf)
                br_txt.Dispose()

                br_sub = Drawing.SolidBrush(Drawing.Color.FromArgb(150, 158, 174))
                g.DrawString("Starting…", msg_font, br_sub, Drawing.RectangleF(0.0, float(130 * scale), float(w_px), float(20 * scale)), sf)
                br_sub.Dispose()

            form.HandleCreated += _on_handle_created
            form.Paint += _on_paint

            def _on_closed(_s, _e):
                title_font.Dispose()
                msg_font.Dispose()
                sf.Dispose()

            form.FormClosed += _on_closed

            with lock:
                if box["closed"]:
                    return
                box["form"] = form

            WinForms.Application.Run(form)
        except Exception as e:
            log(f"native splash failed: {e}")

    try:
        import clr
        clr.AddReference("System.Threading")
        from System.Threading import ApartmentState, Thread, ThreadStart
        th = Thread(ThreadStart(_run_splash))
        th.SetApartmentState(ApartmentState.STA)
        th.IsBackground = True
        th.Start()
    except Exception as e:
        log(f"splash thread start failed: {e}")

    def close_splash():
        with lock:
            box["closed"] = True
            f = box.get("form")
        if f is not None:
            try:
                import System.Windows.Forms as WinForms
                if not getattr(f, "IsDisposed", False):
                    f.BeginInvoke(WinForms.MethodInvoker(lambda: (f.Hide(), f.Close())))
            except Exception:
                pass

    return close_splash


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


class Api:
    """Everything the page may call. Keep it thin: the work is in orbi_engine.Engine."""

    def __init__(self, engine, window_box=None, is_popup=False):
        self._engine = engine
        self._window = window_box if window_box is not None else {}          # leading underscore: not exposed to JS
        self._is_popup = bool(is_popup)

    def log(self, text):
        """The page reports its own errors here."""
        log(("popup page: " if self._is_popup else "page: ") + str(text))
        return True

    def start(self):
        return self._engine.start()

    def ui_ready(self):
        if not self._is_popup:
            fn = self._window.get("on_ui_ready")
            if callable(fn):
                fn()
        return True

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

    def check_key(self, mode):
        return self._engine.check_key(mode)

    def local_ai_status(self, fresh=True):
        return self._engine.local_ai_status(bool(fresh))

    def install_local_ai(self, model=""):
        return self._engine.install_local_ai(model)

    def cancel_local_ai_install(self):
        return self._engine.cancel_local_ai_install()

    def delete_local_ai_model(self, model):
        return self._engine.delete_local_ai_model(model)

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

    def home_discover(self):
        return self._engine.home_discover()

    def home_pair(self, ip, code):
        return self._engine.home_pair(ip, code)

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

    # Phone Remote server (LAN HTTP + SSE for Orbi Android & mobile browsers)
    def remote_status(self):
        return self._engine.remote_status()

    def remote_start(self, port=None):
        return self._engine.remote_start(port)

    def remote_stop(self):
        return self._engine.remote_stop()

    def remote_new_pin(self):
        return self._engine.remote_new_pin()

    def remote_disconnect_all(self):
        return self._engine.remote_disconnect_all()

    # the window itself (always on top, rounded floating popup, native drag/resize, minimize)
    def window(self, what, value=None):
        target = self._window.get("popup_w") if self._is_popup else self._window.get("w")
        try:
            if what == "on_top":
                fn = self._window.get("set_on_top")
                if callable(fn):
                    fn(target, bool(value))
            elif what == "size":
                fn = self._window.get("set_size")
                if callable(fn) and isinstance(value, (list, tuple)) and len(value) >= 2:
                    fn(target, int(value[0]), int(value[1]))
            elif what == "minimize":
                fn = self._window.get("minimize_main")
                if callable(fn):
                    fn()
            elif what == "drag":
                fn = self._window.get("native_drag")
                if callable(fn):
                    fn(target, 2)               # HTCAPTION
            elif what == "resize_drag":
                fn = self._window.get("native_drag")
                if callable(fn):
                    fn(target, 17)              # HTBOTTOMRIGHT
            elif what == "dismiss_popup":
                fn = self._window.get("dismiss_popup")
                if callable(fn):
                    fn()
            elif what == "open_main":
                fn = self._window.get("open_main")
                if callable(fn):
                    fn()
            elif what == "compact":
                want = bool(value)
                fn = self._window.get("set_popup")
                if callable(fn):
                    fn(want, user_initiated=True)
            elif what == "popup_height":
                fn = self._window.get("set_popup_height")
                if callable(fn) and value is not None:
                    fn(target, int(value))
            elif what == "popup_border":
                fn = self._window.get("style_popup_frame")
                if callable(fn) and isinstance(value, str):
                    fn(target, value)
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
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, "Orbi", 0x30)
        elif sys.platform == "darwin":
            import subprocess
            safe = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
            subprocess.run(["osascript", "-e", f'display alert "Orbi" message "{safe}"'], check=False)
    except Exception:
        pass


def run() -> None:
    _hooks()
    log("start")
    start_min = _wants_minimized()
    close_splash = _start_native_splash() if not start_min else (lambda: None)
    try:
        import webview
    except ImportError:
        close_splash()
        _missing("The new Orbi window needs pywebview.\n\nOpen a terminal and run:\n    pip install pywebview\n\n"
                 "The old window (Orbi.pyw) still works without it.")
        return
    if not os.path.exists(DIST):
        close_splash()
        _missing("The web UI is not built yet (web/dist/index.html is missing).\n\n"
                 "In the orbi\\web folder run:\n    npm install\n    npm run build")
        return

    from orbi_engine import Engine

    window_box = {
        "is_minimized": False,
        "is_compact": False,
        "dismissed": False,
        "popup_moved": False,
    }
    main_ready = threading.Event()
    popup_ready = threading.Event()
    splash_done = threading.Event()
    closing = threading.Event()
    emit_queue: queue.Queue = queue.Queue()

    # ------------------------------------------------------------ thread-safe WinForms + Win32 helpers
    def _win_form(win):
        if win is None or os.name != "nt":
            return None
        try:
            from webview.platforms import winforms
            return winforms.BrowserView.instances.get(win.uid)
        except Exception:
            return None

    def _ui_call(win, fn, async_call: bool = False) -> bool:
        form = _win_form(win)
        if form is None:
            return False
        try:
            if getattr(form, "IsDisposed", False) or getattr(form, "Disposing", False):
                return False
            from webview.platforms import winforms
            inv = winforms.WinForms.MethodInvoker(lambda: _safe_form_call(form, fn))
            if form.InvokeRequired:
                if async_call:
                    form.BeginInvoke(inv)
                else:
                    form.Invoke(inv)
            else:
                fn(form)
            return True
        except Exception as e:
            log(f"ui_call failed: {e}")
            return False

    def _safe_form_call(form, fn) -> None:
        try:
            if not getattr(form, "IsDisposed", False):
                fn(form)
        except Exception as e:
            log(f"form_call failed: {e}")

    def _hex_to_colorref(hex_color: str, fallback: int = 0x0040312B) -> int:
        try:
            s = hex_color.strip().lstrip("#")
            if len(s) == 6:
                r = int(s[0:2], 16)
                g = int(s[2:4], 16)
                b = int(s[4:6], 16)
                return (b << 16) | (g << 8) | r
        except Exception:
            pass
        return fallback

    def _style_popup_frame(win, border_hex: str = "#2B3140") -> None:
        """Apply crisp hardware-antialiased Windows 11 DWM rounded corners & 1px border (no jagged GDI SetWindowRgn)."""
        if os.name != "nt":
            return

        def _do(form):
            import ctypes
            hwnd = int(form.Handle.ToInt64())
            if not hwnd:
                return
            try:
                build = getattr(sys.getwindowsversion(), "build", 0)
            except Exception:
                build = 0
            try:
                dwmapi = ctypes.WinDLL("dwmapi")
                dark = ctypes.c_int(1)
                dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
                if build >= 22000:
                    pref = ctypes.c_int(2)          # DWMWCP_ROUND: native GPU-antialiased rounded corners
                    dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
                    colorref = ctypes.c_uint32(_hex_to_colorref(border_hex))
                    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(colorref), ctypes.sizeof(colorref))
            except Exception as e:
                log(f"popup DWM frame style failed: {e}")

        _ui_call(win, _do, async_call=True)

    def _set_popup_height(win, height_css: int) -> None:
        """Smoothly rescale popup height (growing upward from bottom edge so the input bar stays anchored)."""
        if win is None:
            return
        if os.name != "nt":
            try:
                h_clamped = max(128, min(640, int(height_css)))
                win.resize(max(340, int(getattr(win, "width", 460) or 460)), h_clamped)
            except Exception as e:
                log(f"mac popup resize failed: {e}")
            return

        def _do(form):
            import ctypes
            from ctypes import wintypes
            hwnd = int(form.Handle.ToInt64())
            if not hwnd:
                return
            user32 = ctypes.WinDLL("user32")
            scale = float(getattr(form, "_scale", 1.0) or 1.0)
            rc = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
                return
            cur_w = int(rc.right - rc.left)
            cur_h = int(rc.bottom - rc.top)
            if cur_w <= 0:
                cur_w = int(460 * scale)

            # Active monitor work area (falls back to primary work area)
            work = wintypes.RECT()
            got_work = False
            try:
                class _MONITORINFO(ctypes.Structure):
                    _fields_ = [
                        ("cbSize", wintypes.DWORD),
                        ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD),
                    ]

                hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
                if hmon:
                    mi = _MONITORINFO()
                    mi.cbSize = ctypes.sizeof(_MONITORINFO)
                    if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                        work = mi.rcWork
                        got_work = True
            except Exception:
                got_work = False
            if not got_work:
                user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work), 0)

            pad = int(12 * scale)
            work_h = max(int(200 * scale), int(work.bottom - work.top))
            min_h = int(128 * scale)
            max_h = max(min_h, min(int(560 * scale), work_h - pad * 2))
            new_h = max(min_h, min(max_h, int(round(height_css * scale))))
            if abs(new_h - cur_h) < max(2, int(2 * scale)):
                return

            new_y = int(rc.bottom - new_h)
            if new_y < work.top + pad:
                new_y = int(work.top + pad)
            if new_y + new_h > work.bottom - pad:
                new_y = max(int(work.top + pad), int(work.bottom - pad - new_h))

            # SWP_NOACTIVATE (0x0010) | SWP_NOZORDER (0x0004)
            user32.SetWindowPos(hwnd, 0, int(rc.left), int(new_y), int(cur_w), int(new_h), 0x0010 | 0x0004)
            try:
                form.PerformLayout()
            except Exception:
                pass

        _ui_call(win, _do, async_call=True)

    def _native_drag(win, hit_code: int) -> None:
        if os.name != "nt":
            return

        def _do(form):
            import ctypes
            hwnd = int(form.Handle.ToInt64())
            if not hwnd:
                return
            user32 = ctypes.WinDLL("user32")
            user32.ReleaseCapture()
            user32.PostMessageW(hwnd, 0x00A1, int(hit_code), 0)   # WM_NCLBUTTONDOWN (non-blocking)

        _ui_call(win, _do, async_call=True)

    def _set_on_top(win, on_top: bool) -> None:
        if win is None:
            return
        if os.name != "nt":
            try:
                win.on_top = bool(on_top)
            except Exception as e:
                log(f"set_on_top failed: {e}")
            return
        _ui_call(win, lambda f: setattr(f, "TopMost", bool(on_top)), async_call=True)

    def _set_size(win, width: int, height: int) -> None:
        if win is None:
            return
        if os.name != "nt":
            try:
                win.resize(int(width), int(height))
            except Exception as e:
                log(f"set_size failed: {e}")
            return
        def _do(form):
            import ctypes
            hwnd = int(form.Handle.ToInt64())
            scale = float(getattr(form, "_scale", 1.0) or 1.0)
            ctypes.WinDLL("user32").SetWindowPos(
                hwnd, 0, 0, 0, int(width * scale), int(height * scale), 0x0002 | 0x0004 | 0x0010,
            )
        _ui_call(win, _do, async_call=True)

    window_box["native_drag"] = _native_drag
    window_box["set_on_top"] = _set_on_top
    window_box["set_size"] = _set_size
    window_box["set_popup_height"] = _set_popup_height
    window_box["style_popup_frame"] = _style_popup_frame

    icon_path = os.path.join(HERE, "icon.ico")
    _icon_handles = []

    def _apply_windows_icon(win=None) -> None:
        """Apply icon.ico to Win32 titlebar, taskbar, Alt+Tab, and enable dark titlebar on Windows."""
        if os.name != "nt" or not os.path.exists(icon_path):
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                ctypes.c_int, ctypes.c_int, wintypes.UINT,
            ]
            user32.LoadImageW.restype = wintypes.HANDLE
            user32.SendMessageW.argtypes = [
                wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_void_p,
            ]
            user32.SendMessageW.restype = ctypes.c_ssize_t
            user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            user32.GetWindowThreadProcessId.restype = wintypes.DWORD

            if not _icon_handles:
                h_small = user32.LoadImageW(None, icon_path, 1, 16, 16, 0x0010)
                h_big = user32.LoadImageW(None, icon_path, 1, 48, 48, 0x0010) or \
                    user32.LoadImageW(None, icon_path, 1, 0, 0, 0x0010 | 0x0040)
                _icon_handles.extend([h_small, h_big])
            h_small, h_big = _icon_handles[0], _icon_handles[1]

            hwnds = []
            form = _win_form(win) if win is not None else None
            if form is not None:
                try:
                    hwnds.append(int(form.Handle.ToInt64()))
                except Exception:
                    pass
            if not hwnds:
                pid = kernel32.GetCurrentProcessId()
                WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

                def _enum_cb(hwnd, _lparam):
                    win_pid = wintypes.DWORD(0)
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(win_pid))
                    if win_pid.value == pid:
                        hwnds.append(hwnd)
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
            for hwnd in hwnds:
                if h_small:
                    user32.SendMessageW(hwnd, 0x0080, 0, h_small)
                if h_big:
                    user32.SendMessageW(hwnd, 0x0080, 1, h_big)
                if dwmapi is not None:
                    for attr in (20, 19):
                        try:
                            dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
                        except Exception:
                            pass
        except Exception as e:
            log(f"apply icon failed: {e}")

    popup_lock = threading.Lock()

    def _ensure_popup():
        pw_win = window_box.get("popup_w")
        if pw_win is not None or closing.is_set():
            return pw_win
        with popup_lock:
            pw_win = window_box.get("popup_w")
            if pw_win is not None or closing.is_set():
                return pw_win
            url_popup = pathlib.Path(DIST).as_uri() + "#orbi-popup"
            pw_win = webview.create_window(
                "Orbi", url_popup, js_api=Api(engine, window_box, is_popup=True),
                width=460, height=144, min_size=(340, 128),
                frameless=True, easy_drag=(os.name != "nt"), on_top=True, resizable=True, hidden=True, shadow=True,
                background_color="#0A0B0E", text_select=True,
            )
            window_box["popup_w"] = pw_win

            def on_popup_loaded():
                popup_ready.set()
                _style_popup_frame(pw_win)

            def on_popup_shown():
                _style_popup_frame(pw_win)

            def on_popup_resized(_w=None, _h=None):
                if window_box.get("is_compact"):
                    _ui_call(pw_win, lambda f: f.PerformLayout(), async_call=True)

            def on_popup_moved(_x=None, _y=None):
                if window_box.get("is_compact"):
                    window_box["popup_moved"] = True

            def on_popup_closing():
                if not closing.is_set():
                    _dismiss_popup()
                    return False

            if hasattr(pw_win.events, "shown"):
                pw_win.events.shown += on_popup_shown
            if hasattr(pw_win.events, "resized"):
                pw_win.events.resized += on_popup_resized
            if hasattr(pw_win.events, "moved"):
                pw_win.events.moved += on_popup_moved
            pw_win.events.loaded += on_popup_loaded
            pw_win.events.closing += on_popup_closing
            return pw_win

    # ------------------------------------------------------------ dedicated crisp floating popup window
    def _set_popup(want: bool, user_initiated: bool = False) -> None:
        if closing.is_set():
            return
        if want:
            pw_win = _ensure_popup()
            if pw_win is None:
                return
            window_box["is_compact"] = True
            if user_initiated:
                window_box["dismissed"] = False

            def _open_after_ready():
                popup_ready.wait(3.0)

                def _show_popup(form):
                    if os.name == "nt":
                        import ctypes
                        from ctypes import wintypes
                        hwnd = int(form.Handle.ToInt64())
                        scale = float(getattr(form, "_scale", 1.0) or 1.0)
                        user32 = ctypes.WinDLL("user32")
                        form.TopMost = True
                        try:
                            wb = getattr(getattr(form, "browser", None), "webview", None)
                            if wb is not None:
                                wb.ZoomFactor = 1.0
                        except Exception:
                            pass
                        if not window_box.get("popup_moved"):
                            rect = wintypes.RECT()
                            if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                                pw_px = int(460 * scale)
                                ph_px = int(144 * scale)
                                tx = rect.left + (rect.right - rect.left - pw_px) // 2
                                ty = max(rect.top + 16, rect.bottom - ph_px - 24)
                                user32.SetWindowPos(hwnd, -1, int(tx), int(ty), pw_px, ph_px, 0x0010 | 0x0040)
                            else:
                                form.Show()
                        else:
                            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0040)
                        user32.ShowWindow(hwnd, 4)
                        try:
                            form.PerformLayout()
                        except Exception:
                            pass
                    else:
                        form.Show()

                if os.name == "nt":
                    _ui_call(pw_win, _show_popup, async_call=True)
                    _style_popup_frame(pw_win)
                else:
                    try:
                        pw_win.on_top = True
                        pw_win.show()
                    except Exception as e:
                        log(f"popup show failed: {e}")
                emit_queue.put({"type": "popup", "active": True})

            if popup_ready.is_set():
                _open_after_ready()
            else:
                threading.Thread(target=_open_after_ready, daemon=True).start()
        else:
            window_box["is_compact"] = False
            pw_win = window_box.get("popup_w")
            if pw_win is not None:
                if os.name == "nt":
                    _ui_call(pw_win, lambda f: f.Hide(), async_call=True)
                else:
                    try:
                        pw_win.hide()
                    except Exception:
                        pass

    def _dismiss_popup() -> None:
        window_box["dismissed"] = True
        _set_popup(False, user_initiated=False)

    def _minimize_main() -> None:
        w = window_box.get("w")
        if w is None:
            return
        if os.name != "nt":
            try:
                w.minimize()
            except Exception:
                pass
            return

        def _do(form):
            from webview.platforms import winforms
            form.WindowState = winforms.WinForms.FormWindowState.Minimized

        _ui_call(w, _do, async_call=True)

    def _open_main() -> None:
        window_box["dismissed"] = False
        window_box["is_minimized"] = False
        _set_popup(False, user_initiated=False)
        w = window_box.get("w")
        if w is None:
            return
        if os.name != "nt":
            try:
                w.restore()
                w.show()
            except Exception:
                pass
            return

        def _do(form):
            from webview.platforms import winforms
            if form.WindowState == winforms.WinForms.FormWindowState.Minimized:
                form.WindowState = winforms.WinForms.FormWindowState.Normal
            form.Show()
            form.Activate()

        _ui_call(w, _do, async_call=True)

    window_box["set_popup"] = _set_popup
    window_box["dismiss_popup"] = _dismiss_popup
    window_box["minimize_main"] = _minimize_main
    window_box["open_main"] = _open_main

    # ------------------------------------------------------------ single serialized emitter thread (both windows)
    def _emit_pump() -> None:
        while not closing.is_set():
            if not main_ready.is_set() and not popup_ready.is_set():
                main_ready.wait(0.2)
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
            payload = json.dumps(_json_safe(batch), ensure_ascii=True)
            script = (
                f"try{{window.__orbi&&(window.__orbi.receiveBatch"
                f"?window.__orbi.receiveBatch({payload})"
                f":{payload}.forEach(window.__orbi.receive))}}catch(e){{}}void 0;"
            )
            for ev_flag, key in ((main_ready, "w"), (popup_ready, "popup_w")):
                win = window_box.get(key)
                if win is None or closing.is_set() or not ev_flag.is_set():
                    continue
                try:
                    win.evaluate_js(script)
                except Exception as e:
                    log(f"emit({key}) failed: {e}")

    threading.Thread(target=_emit_pump, daemon=True, name="web-emit-pump").start()

    def _maybe_show_background_popup(event: dict) -> None:
        """Auto-open rounded floating popup on background activity (listening/thinking/speaking/confirm)."""
        if closing.is_set():
            return
        etype = event.get("type")
        if etype == "state":
            st = event.get("state")
            if st == "listening":
                window_box["dismissed"] = False
            active_bg = st in ("listening", "thinking", "speaking")
        elif etype == "confirm":
            active_bg = True
        else:
            return
        if not active_bg:
            return
        if window_box.get("dismissed") or window_box.get("is_compact"):
            return
        if not window_box.get("is_minimized"):
            return
        if not bool(engine.cfg.get("popup_on_background", True)):
            return
        _set_popup(True, user_initiated=False)

    def emit(event: dict) -> None:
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

    # Main window MUST be created first so pywebview assigns uid='master' to it; start hidden behind native splash on Windows.
    url_main = pathlib.Path(DIST).as_uri() + "#orbi"
    w = webview.create_window(
        "Orbi", url_main, js_api=Api(engine, window_box, is_popup=False),
        width=1120, height=780, min_size=(380, 480), hidden=(os.name == "nt"),
        background_color="#0A0B0E", text_select=True,
    )
    window_box["w"] = w

    def _finish_splash() -> None:
        if splash_done.is_set() or closing.is_set():
            return
        splash_done.set()

        if os.name == "nt":
            def _reveal_main(form):
                _apply_windows_icon(w)
                if start_min:
                    from webview.platforms import winforms
                    window_box["is_minimized"] = True
                    form.WindowState = winforms.WinForms.FormWindowState.Minimized
                    form.Show()
                else:
                    form.Show()
                    form.Activate()

            _ui_call(w, _reveal_main, async_call=True)
        else:
            try:
                if start_min:
                    window_box["is_minimized"] = True
                    w.minimize()
                else:
                    w.show()
            except Exception:
                pass
        close_splash()

        if start_min and engine.cfg.get("popup_when_minimized", False):
            threading.Timer(0.2, lambda: _set_popup(True, user_initiated=False)).start()
        else:
            # Pre-warm popup window in the background AFTER main UI is visible so popup opens instantly later
            threading.Timer(1.2, lambda: threading.Thread(target=_ensure_popup, daemon=True).start()).start()

    window_box["on_ui_ready"] = _finish_splash
    threading.Timer(8.0, _finish_splash).start()

    def on_main_loaded():
        main_ready.set()
        if start_min:
            _finish_splash()

    def on_main_minimized():
        if closing.is_set():
            return
        if window_box.get("dismissed"):
            window_box["is_minimized"] = True
            return
        window_box["is_minimized"] = True
        if engine.cfg.get("popup_when_minimized", False) and not window_box.get("is_compact"):
            _set_popup(True, user_initiated=False)

    def on_main_restored():
        if closing.is_set():
            return
        window_box["is_minimized"] = False
        window_box["dismissed"] = False
        if window_box.get("is_compact"):
            _set_popup(False, user_initiated=False)

    def on_main_closing():
        if closing.is_set():
            return
        closing.set()
        main_ready.clear()
        popup_ready.clear()
        emit_queue.put(None)
        close_splash()
        extra = window_box.pop("popup_w", None)
        if extra is not None:
            if os.name == "nt":
                _ui_call(extra, lambda f: (f.Hide(), f.Close()), async_call=True)
            else:
                try:
                    extra.destroy()
                except Exception:
                    pass
        t = threading.Thread(target=lambda: engine.close(), daemon=True)
        t.start()
        t.join(3)
        log("closing")

    if hasattr(w.events, "minimized"):
        w.events.minimized += on_main_minimized
    if hasattr(w.events, "restored"):
        w.events.restored += on_main_restored
    w.events.loaded += on_main_loaded
    w.events.closing += on_main_closing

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
