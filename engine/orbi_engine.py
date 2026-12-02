"""Orbi's engine without any window (stage 2 of the WebView2 plan, 28 Nov).

The web window (orbi_web.py) and later any other shell talk to Orbi only through this class:
- the window calls Engine methods (send, stop, new_chat, set_mode, set_model, set_language, ...)
- the engine tells the window what happens through one callback: emit(event: dict)

Events (all are plain JSON-able dicts with a "type"):
  {"type": "state",   "state": "idle|listening|thinking|speaking|error", "status": "..."}
  {"type": "message", "role": "user|jarvis|note|warn", "text": "...", "model": "...", "modelLabel": "...", "ts": "HH:MM"}
  {"type": "step",    "event": {...}}                 live step of a CLI AI (same dicts as ActivityDrawer gets)
  {"type": "draft",   "text": "..."}                  recognised speech, for the text box (review before sending)
  {"type": "submit_draft"}                            talk key tapped: send what is in the text box now
  {"type": "confirm", "id": "c1", "question": "...", "folder": "...", "canAlways": bool}
  {"type": "info",    ...}                            mode / model / language / mute changed: see info()
  {"type": "timer",   "kind": "...", "data": "..."}   timer start / update / done (skills.py)
  {"type": "usage"}                                   usage numbers changed
  {"type": "quit"}                                    "goodbye": the window should close

The old Qt window (app.py) still has its own copy of this flow (win_talk.py). It moves onto this engine later,
when the web window can do everything the Qt one does.
"""
import itertools
import os
import sys
import threading
import time
from datetime import datetime

import chats
import core
import lang
import skills
import thinking
import words
from core import Assistant, save_config
from lang import t

KEY_NAMES = {0x04: "Middle Click", 0x05: "Mouse 4", 0x06: "Mouse 5", 0x13: "Pause", 0x14: "Caps Lock",
             0x20: "Space", 0x91: "Scroll Lock", 0xA0: "Left Shift", 0xA1: "Right Shift", 0xA2: "Left Ctrl",
             0xA3: "Right Ctrl", 0xA4: "Left Alt", 0xA5: "Right Alt"}

# which config key holds the model of each AI, and the prefix its model ids get in brain_smart.model_label
MODEL_KEYS = {"claude_pro": ("claude_pro_model", "pro:"), "claude": ("claude_model", ""),
              "gemini": ("gemini_model", ""), "openrouter": ("openrouter_model", "openrouter:"),
              "antigravity": ("antigravity_model", "ag:"), "opencode": ("opencode_model", "opencode:"),
              "local": ("local_ai_model", "local:")}


def key_name(vk: int) -> str:
    if vk in KEY_NAMES:
        return KEY_NAMES[vk]
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    if 0x30 <= vk <= 0x5A:
        return chr(vk)
    return f"Key {vk}"


def key_down(vk: int) -> bool:
    """Is this key (or mouse button) held right now, also while another app (a game) has focus."""
    if sys.platform == "darwin":
        import mac_keys
        return mac_keys.down(vk)
    if os.name != "nt":
        return False
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def model_label(model_id: str) -> str:
    if model_id == "orbi:tools":
        return t("Orbi Tools (instant)", "Orbi Tools (heti)")
    try:
        from brain_smart import model_label as _label
        return _label(model_id)
    except Exception:
        return model_id or ""


def models_for(mode: str, cfg: dict | None = None) -> list:
    """[(id, name, desc)] the AI menu offers for one AI. Empty when that AI has one fixed model."""
    try:
        if mode == "local":
            import local_ai
            base = list(local_ai.available_models_for_menu(cfg))
        elif mode == "claude_pro":
            from brain_claude_pro import PRO_MODELS
            base = [("default", t("Default", "Oletus"), "")] + [(m, n, "") for m, n in PRO_MODELS]
        elif mode == "claude":
            import usage
            base = [(m, n, d) for m, n, d in usage.MODELS]
        elif mode == "antigravity":
            import brain_antigravity
            base = [(m[0], m[1], m[2] if len(m) > 2 else "") for m in brain_antigravity.models_for_plan(cfg)]
        else:
            mod = {"gemini": "brain_gemini", "openrouter": "brain_openrouter",
                   "opencode": "brain_opencode"}.get(mode)
            if not mod:
                return []
            base = [(m[0], m[1], m[2] if len(m) > 2 else "") for m in __import__(mod).MODELS]
        try:
            import model_catalog
            return model_catalog.merge_with_custom(mode, base, cfg)
        except Exception:
            return base
    except Exception:
        return []


class Engine:
    def __init__(self, emit=None, cfg: dict | None = None, assistant=None, recorder=None, voice=None):
        self._raw_emit = emit or (lambda event: None)
        self.emit = self._dispatch_event
        self.cfg = cfg if cfg is not None else core.load_config()
        self.assistant = assistant or Assistant(self.cfg)
        self.log = chats.ChatLog()
        self.state = "idle"
        self._last_status = ""
        self._live_steps: list = []
        self._pending_confirm: dict | None = None
        self._remote = None
        self.busy = False
        self.cancelled = False
        self.queue: list = []                  # [(text, spoken)] sent while Orbi was busy
        self._confirms: dict = {}              # id -> holder waiting for the user's answer
        self._ids = itertools.count(1)
        self._draft_heard = None               # what the recognizer wrote, to learn the user's word fixes
        self._draft_auto: list = []            # fixes words.apply already made to that text
        self.pick_folder = None                # set by the window: pick_folder(title) -> path or ""
        self.talk_vk = int(self.cfg.get("talk_key", 0xA3))
        self._key_thread = None
        self._key_stop = threading.Event()
        self.talk_started = 0.0
        self._started = False
        text_only = bool(self.cfg.get("text_only", False))
        if recorder is None and not text_only:
            try:
                from recorder import Recorder
                recorder = Recorder(self.cfg.get("microphone", ""), text_only=False, lazy=True)
            except Exception as e:
                print(f"no microphone: {e}")
        self.recorder = recorder
        if voice is None:
            try:
                from voice import Voice
                voice = Voice(self.cfg, muted=text_only or bool(self.cfg.get("voice_muted", False)))
            except Exception as e:
                print(f"no voice: {e}")
        self.voice = voice
        self._wire()

    # ------------------------------------------------------------ wiring the AI callbacks
    def _on_tool(self, name: str) -> None:
        self._turn_used_orbi_tools = True
        self._state("thinking", t("Working...", "Työskentelen..."))

    def _handle_ui_action(self, action: str) -> None:
        act = str(action or "").strip().lower()
        if act == "mute_voice":
            self.set_muted(True)
        elif act == "unmute_voice":
            self.set_muted(False)
        elif act == "new_chat":
            self.log.start()
        self.emit({"type": "ui_action", "action": act})

    def _wire(self):
        a = self.assistant
        self._turn_used_orbi_tools = False
        a.on_tool = self._on_tool
        a.on_usage = lambda *_: self.emit({"type": "usage"})
        a.on_warn = lambda text: self._message("warn", "⚠ " + text)
        a.on_step = lambda text: self._state("thinking", text)
        a.on_step_event = lambda ev: self.emit({"type": "step", "event": ev})
        a.on_confirm = self.ask_confirm
        a.on_ui_action = self._handle_ui_action
        skills.say = lambda text: self._speak(text)
        skills.confirm = lambda question: bool(self.ask_confirm(question)[0])
        skills.on_timer_event = self._timer_event
        skills.MEDIA_RESOLUTION = str(self.cfg.get("media_resolution", "default") or "default").strip().lower()
        try:
            import brain_claude_pro
            brain_claude_pro.pick_folder = lambda title: self.pick_folder(title) if self.pick_folder else ""
        except Exception:
            pass
        try:
            import folder_access
            folder_access.ask = lambda question, folder: self.ask_confirm(question, folder=folder)
        except Exception:
            pass

    # ------------------------------------------------------------ small helpers
    def _dispatch_event(self, event: dict) -> None:
        ev_type = event.get("type") if isinstance(event, dict) else ""
        if ev_type == "state":
            self._last_status = str(event.get("status") or "")
        elif ev_type == "step":
            ev = event.get("event") or {}
            t_ev = ev.get("type")
            if t_ev == "start":
                self._live_steps.append({
                    "desc": str(ev.get("desc") or ev.get("name") or "Working"),
                    "name": str(ev.get("name") or ""),
                    "status": "running",
                    "duration": 0.0,
                })
            elif self._live_steps:
                last = self._live_steps[-1]
                last["status"] = "error" if t_ev == "error" else "done"
                if ev.get("duration"):
                    last["duration"] = float(ev.get("duration") or 0.0)
        elif ev_type == "message" and event.get("role") == "user":
            self._live_steps = []
        elif ev_type == "confirm":
            self._pending_confirm = {
                "id": str(event.get("id") or ""),
                "question": str(event.get("question") or ""),
            }
        try:
            self._raw_emit(event)
        finally:
            srv = self._remote
            if srv is not None and srv.running and ev_type in (
                "state", "message", "step", "info", "timer", "queue", "confirm", "confirm_done", "chat_reset"
            ):
                srv.publish(ev_type, self._sanitize_remote_event(event))

    def _sanitize_remote_event(self, event: dict) -> dict:
        ev = dict(event)
        if ev.get("type") == "info":
            ev.pop("isDev", None)
        if ev.get("type") == "confirm":
            ev["canAlways"] = False
            ev.pop("folder", None)
        return ev

    def _state(self, state: str, status: str = "") -> None:
        self.state = state
        self.emit({"type": "state", "state": state, "status": status})

    def _emit_queue(self) -> None:
        self.emit({"type": "queue", "items": [str(item[0]) for item in self.queue]})

    def _message(self, role: str, text: str, model: str = "", save: bool = True) -> None:
        ts = datetime.now().strftime("%H:%M")
        if save:
            self.log.add(role, text, model, ts=ts)
        think, shown = thinking.split(text) if role == "jarvis" else ("", text)
        self.emit({"type": "message", "role": role, "text": shown, "thinking": think, "model": model,
                   "modelLabel": model_label(model) if model else "", "ts": ts})

    def info(self) -> dict:
        import edition
        import local_ai
        a = self.assistant
        mode = a.mode
        local_name = "Local AI" if local_ai.is_ready_mode(self.cfg) else core.NAMES.get("local", "Orbi Tools")
        modes = [{"id": m, "name": local_name if m == "local" else core.NAMES.get(m, m),
                  "ready": core.has_key(m) if m != "local" else True,
                  "models": [{"id": i, "name": n, "desc": d} for i, n, d in models_for(m, self.cfg)]}
                 for m in ("local",) + tuple(core.allowed_modes(self.cfg))]
        key, prefix = MODEL_KEYS.get(mode, ("", ""))
        cur_id = a.current_model()
        active_model = self.cfg.get(key, "") if key else ""
        if mode == "local" and not local_ai.is_ready_mode(self.cfg):
            active_model = ""
        if not active_model and key and cur_id and (mode != "local" or local_ai.is_ready_mode(self.cfg)):
            active_model = cur_id[len(prefix):] if prefix and cur_id.startswith(prefix) else cur_id
        mode_name = local_name if mode == "local" else core.NAMES.get(mode, mode)
        return {"type": "info", "mode": mode, "modeName": mode_name, "modes": modes,
                "model": active_model, "modelLabel": model_label(cur_id),
                "lang": "fi" if str(self.cfg.get("language", "en-US")).startswith("fi") else "en",
                "muted": bool(getattr(self.voice, "muted", True)), "talkKey": key_name(self.talk_vk),
                "busy": self.busy, "state": self.state, "mic": str(getattr(self.recorder, "name", "") or ""),
                "voiceAvailable": bool(self.recorder is not None and getattr(self.recorder, "available", True)),
                "isDev": not bool(edition.SIMPLE)}

    def _info_changed(self):
        self.emit(self.info())

    def _current_msgs(self) -> list:
        if not self.log.id:
            return []
        chat = chats.get(self.log.id)
        return list(chat.get("msgs") or []) if chat else []

    def _format_msgs(self, raw_msgs: list) -> list:
        out = []
        for m in raw_msgs:
            think, shown = thinking.split(m.get("text", "")) if m.get("role") == "jarvis" else ("", m.get("text", ""))
            out.append({"role": m.get("role"), "text": shown, "thinking": think, "model": m.get("model", ""),
                        "modelLabel": model_label(m.get("model", "")), "ts": m.get("ts", "")})
        return out

    # ------------------------------------------------------------ start / chats
    def start(self) -> dict:
        """Called when a window is ready. Returns info + current/reopened chat."""
        if not self._started:
            self._started = True
            cur = self._current_msgs()
            msgs = []
            if self.cfg.get("reopen_last_chat", True) and not cur:
                last = chats.recent(1)
                if last:
                    msgs = self._open(last[0]["id"])
            elif cur:
                msgs = self._format_msgs(cur)
            if self.recorder is not None:
                threading.Thread(target=self._mic_ready, daemon=True).start()
            self.start_keys()
            if self.cfg.get("remote_autostart", False):
                try:
                    self.remote_start()
                except Exception as e:
                    print(f"remote autostart: {e}")
        else:
            cur = self._current_msgs()
            msgs = self._format_msgs(cur) if cur else []
        out = self.info()
        out["messages"] = msgs
        out["timers"] = self.timers()
        out["remote"] = self.remote_status()
        try:
            out["quick"] = self.quick_items()
        except Exception:
            out["quick"] = []
        return out

    def _mic_ready(self):
        try:
            self.recorder.ensure_ready()
        except Exception as e:
            print(f"microphone: {e}")
        self._info_changed()

    def _open(self, chat_id: str) -> list:
        chat = chats.get(chat_id)
        if not chat:
            return []
        self.log.resume(chat_id)
        self.assistant.load_chat(chats.memory(chat["msgs"]))
        out = []
        for m in chat["msgs"]:
            think, shown = thinking.split(m.get("text", "")) if m.get("role") == "jarvis" else ("", m.get("text", ""))
            out.append({"role": m.get("role"), "text": shown, "thinking": think, "model": m.get("model", ""),
                        "modelLabel": model_label(m.get("model", "")), "ts": m.get("ts", "")})
        return out

    def list_chats(self, limit: int = 50) -> list:
        return [{"id": c["id"], "title": chats.label(c), "started": c.get("started", ""),
                 "count": len(c.get("msgs", []))} for c in chats.recent(limit)]

    def open_chat(self, chat_id: str) -> list:
        if self.busy:
            return []
        msgs = self._open(chat_id)
        self._live_steps = []
        self.emit({"type": "chat_reset", "reason": "open_chat", "id": chat_id, "messages": msgs})
        return msgs

    def delete_chat(self, chat_id: str) -> bool:
        return chats.delete(chat_id)

    def new_chat(self) -> None:
        self.assistant.new_chat()
        self.log.start()
        self._live_steps = []
        self.emit({"type": "chat_reset", "reason": "new_chat", "messages": []})

    def _sync_chat_to_brains(self) -> None:
        try:
            cur = self._current_msgs()
            if cur:
                mem = chats.memory(cur)
                if mem:
                    self.assistant.load_chat(mem)
        except Exception:
            pass

    # ------------------------------------------------------------ AI / model / language / voice
    def set_mode(self, mode: str) -> str:
        if self.busy:
            return t("Wait until Orbi has answered, then change the AI.",
                     "Odota, että Orbi on vastannut, ja vaihda sitten tekoäly.")
        self._sync_chat_to_brains()
        text = self.assistant.set_mode(mode)
        self._message("note", text, save=False)
        self._info_changed()
        return text

    def set_model(self, mode: str, model_id: str) -> str:
        if self.busy:
            return t("Wait until Orbi has answered, then change the AI.",
                     "Odota, että Orbi on vastannut, ja vaihda sitten tekoäly.")
        key, prefix = MODEL_KEYS.get(mode, ("", ""))
        if not key:
            return ""
        if self.cfg.get(key) != model_id:
            self.cfg[key] = model_id
            save_config(self.cfg)
            brain = self.assistant.brains.get(mode)
            if brain and hasattr(brain, "reset"):
                brain.reset()                 # new model = new conversation (same as the Qt window)
        if self.assistant.mode != mode:
            self.assistant.set_mode(mode)
        self._sync_chat_to_brains()
        text = t(f"Now using {model_label(prefix + model_id)}.", f"Nyt käytössä {model_label(prefix + model_id)}.")
        self._message("note", text, save=False)
        self._info_changed()
        return text

    def set_language(self, code: str) -> str:
        code = "fi" if str(code).lower().startswith("fi") else "en"     # core wants 'fi' or 'en'
        text = self.assistant.set_language(code)
        self._message("note", text, save=False)
        self._info_changed()
        return text

    def set_muted(self, muted: bool) -> None:
        if self.voice is None:
            return
        self.voice.muted = bool(muted)
        self.cfg["voice_muted"] = bool(muted)
        save_config(self.cfg)
        if muted:
            self.voice.stop()
        self._info_changed()

    # ------------------------------------------------------------ sending
    def send(self, text: str, spoken: bool = False, ephemeral: bool = False) -> None:
        """The user sent this (typed, or a checked voice draft). Runs in a worker thread."""
        text = (text or "").strip()
        if not text:
            return
        if self._draft_heard is not None:     # a voice draft the user may have fixed: learn the fixes
            try:
                words.learn(self._draft_heard, text, self.cfg.get("language", "en-US"), self._draft_auto)
            except Exception:
                pass
            self._draft_heard = None
            spoken = True
        if self.busy:
            self.queue.append((text, spoken, bool(ephemeral)))
            self._emit_queue()
            return
        if not hasattr(self, "_ephemeral_buffer"):
            self._ephemeral_buffer: list = []
        if ephemeral:
            self._ephemeral_buffer.append(("user", text, "", datetime.now().strftime("%H:%M")))
        self._message("user", text, save=not ephemeral)
        self.busy = True
        self.cancelled = False
        if self.voice is not None:
            self.voice.stop()
        threading.Thread(target=self._process, args=(text, spoken, bool(ephemeral)), daemon=True).start()

    def remove_queued(self, index: int) -> list:
        try:
            idx = int(index)
            if 0 <= idx < len(self.queue):
                self.queue.pop(idx)
        except Exception:
            pass
        self._emit_queue()
        return [str(item[0]) for item in self.queue]

    def save_popup_chat(self) -> bool:
        """Persist ephemeral popup messages into chat history so follow-ups continue saved."""
        buf = list(getattr(self, "_ephemeral_buffer", []))
        if not buf:
            return True
        try:
            self.log.start()
            for role, text, model, ts in buf:
                self.log.add(role, text, model, ts=ts)
            self._ephemeral_buffer = []
            return True
        except Exception:
            return False

    def discard_popup_chat(self) -> bool:
        """Discard unsaved ephemeral popup buffer without polluting saved chats."""
        self._ephemeral_buffer = []
        return True

    def stop(self) -> None:
        self.cancelled = True
        self.queue.clear()
        self._emit_queue()
        self.assistant.stop()
        if self.recorder is not None and getattr(self.recorder, "recording", False):
            try:
                self.recorder.stop()
            except Exception:
                pass
        if self.voice is not None:
            self.voice.stop()
        for h in list(self._confirms.values()):
            h["event"].set()
        self.busy = False
        self._state("idle", t("Stopped.", "Pysäytetty."))

    def _live_voice(self, spoken: bool):
        if self.voice is None or self.voice.muted or self.assistant.mode not in core.LIVE_TEXT:
            return None
        import voice as voice_mod
        return voice_mod.LiveVoice(self.voice, spoken or bool(self.cfg.get("read_typed_replies", False)), "",
                                   on_start=lambda: self._state("speaking", ""))

    def _process(self, text: str, spoken: bool, ephemeral: bool = False) -> None:
        live = None
        self._turn_used_orbi_tools = False
        try:
            self._state("thinking", model_label(self.assistant.current_model()))
            live = self._live_voice(spoken)
            self.assistant.on_text = live.on_text if live else None
            try:
                reply = self.assistant.handle(text, spoken=spoken)
            finally:
                self.assistant.on_text = None
            if self.cancelled:
                return
            if reply is Assistant.EXIT:
                self._message("note", t("Closing.", "Suljetaan."), save=False)
                self.emit({"type": "quit"})
                return
            self._info_changed()               # voice commands can change the AI / language
            model = self.assistant.last_answer_by or ""
            if model and model != "orbi:tools" and self._turn_used_orbi_tools:
                model = f"{model}|+orbitools"
            think, answer = thinking.split(reply or "")
            import voice as voice_mod
            answer, summary = voice_mod.split_summary(answer)
            shown = thinking.join(think, answer)
            if model:
                if ephemeral:
                    if not hasattr(self, "_ephemeral_buffer"):
                        self._ephemeral_buffer = []
                    self._ephemeral_buffer.append(("jarvis", shown, model, datetime.now().strftime("%H:%M")))
                self._message("jarvis", shown, model, save=not ephemeral)
            else:
                self._message("note", shown, save=False)
            if live and live.started:          # already speaking while it was written: say the rest
                live.finish(reply)
            elif summary:
                self._say(summary)
            elif spoken or self.cfg.get("read_typed_replies", False):
                self._say(thinking.strip(answer))
        except Exception as e:
            if not self.cancelled:
                self._message("warn", t(f"Error: {e}", f"Virhe: {e}"), save=False)
                self._state("error", t("Something went wrong", "Jokin meni vikaan"))
                return
        finally:
            if live:
                live.close()
            self.busy = False
        if not self.cancelled:
            self._state("idle", "")
            if self.queue:
                nxt = self.queue.pop(0)
                self._emit_queue()
                nxt_text = nxt[0]
                nxt_spoken = nxt[1] if len(nxt) > 1 else False
                nxt_ephemeral = nxt[2] if len(nxt) > 2 else False
                self.send(nxt_text, nxt_spoken, ephemeral=nxt_ephemeral)

    def _say(self, text: str) -> None:
        if self.voice is None or self.voice.muted or not text:
            return
        self._state("speaking", "")
        try:
            self.voice.say(text)
        except Exception as e:
            print(f"voice error: {e}")

    def speak_text(self, text: str) -> bool:
        """Speak any assistant reply on demand when user clicks the Speak icon."""
        clean = thinking.strip(str(text or "")).strip()
        if self.voice is None or not clean:
            return False
        def _run():
            try:
                self.voice.stop()
                self._state("speaking", "")
                self.voice.say(clean, force=True)
            except Exception as e:
                print(f"speak_text error: {e}")
            finally:
                if not self.busy:
                    self._state("idle", "")
        threading.Thread(target=_run, daemon=True, name="voice-replay").start()
        return True

    def test_voice(self) -> bool:
        """Speak a short voice test sample at the current speed (Settings > Voice > Test)."""
        if self.voice is None:
            return False
        sample = t("Orbi voice test. Everything sounds clear and ready.",
                   "Orbi-äänitesti. Kaikki kuuluu selkeästi ja valmiina.")
        def _run():
            try:
                self.voice.say(sample, force=True)
            except Exception as e:
                print(f"voice test error: {e}")
        threading.Thread(target=_run, daemon=True, name="voice-test").start()
        return True

    def open_url(self, url: str) -> bool:
        """Open a safe external https:// link in the user's default browser."""
        u = str(url or "").strip()
        if not u.startswith(("https://", "http://")):
            return False
        try:
            import webbrowser
            webbrowser.open(u)
            return True
        except Exception:
            return False

    def _speak(self, text: str) -> None:
        """Timers and other skills speak on their own (background thread)."""
        self._message("note", text, save=False)
        self._say(text)
        if not self.busy:
            self._state("idle", "")

    # ------------------------------------------------------------ confirm (AI asks: may I?)
    def ask_confirm(self, question, folder=None, always=False):
        """Called from a worker thread. Shows the question in the window and waits for answer_confirm()."""
        cid = f"c{next(self._ids)}"
        holder = {"event": threading.Event(), "ok": False, "add_trusted": False}
        self._confirms[cid] = holder
        self.emit({"type": "confirm", "id": cid, "question": str(question), "folder": folder or "",
                   "canAlways": bool(always)})
        if self.voice is not None and not self.voice.muted:
            spoken_q = str(question).split("\n\nFull command:\n", 1)[0]
            threading.Thread(target=self.voice.say, args=(spoken_q[:200],), daemon=True).start()
        holder["event"].wait(120)
        self._confirms.pop(cid, None)
        return holder["ok"], holder["add_trusted"]

    def answer_confirm(self, cid: str, ok: bool, add_trusted: bool = False) -> None:
        h = self._confirms.get(cid)
        if h:
            h["ok"], h["add_trusted"] = bool(ok), bool(add_trusted)
            h["event"].set()
        if self._pending_confirm and self._pending_confirm.get("id") == cid:
            self._pending_confirm = None
        self.emit({"type": "confirm_done", "id": cid})


    # ------------------------------------------------------------ timers
    def _timer_event(self, kind, data=""):
        self.emit({"type": "timer", "kind": kind, "data": data, "timers": self.timers()})
        if kind == "done":
            threading.Timer(0.3, lambda: self.emit({"type": "timer", "kind": "update", "data": "", "timers": self.timers()})).start()

    def timers(self) -> list:
        try:
            return [dict(x) for x in skills.active_timers_info()]
        except Exception:
            return []

    def cancel_timer(self, label: str = "") -> list:
        try:
            skills.cancel_timers(str(label or ""))
        except Exception:
            pass
        cur = self.timers()
        self.emit({"type": "timer", "kind": "update", "data": "", "timers": cur})
        return cur

    # ------------------------------------------------------------ settings (the ones the Qt Settings page has that matter daily)
    BOOL_SETTINGS = {"review_speech": True, "read_typed_replies": False, "start_minimized": False,
                     "popup_on_background": True, "popup_when_minimized": False,
                     "reopen_last_chat": True, "shell_access": False, "smart_model_suggest": True,
                     "local_ai_enabled": False, "local_ai_router": True, "remote_autostart": False,
                     "google_search_grounding": False, "url_context": False}
    PERMISSION_MODES = ("ask_once", "always_ask", "dont_ask", "never")
    MEDIA_RESOLUTIONS = ("default", "low", "medium", "high")
    SAFETY_LEVELS = ("default", "only_high", "off")

    def get_settings(self) -> dict:
        import edition
        import local_ai
        out = {k: bool(self.cfg.get(k, d)) for k, d in self.BOOL_SETTINGS.items()}
        rate = str(self.cfg.get("edge_rate", "+5%"))
        try:
            out["speed"] = int(rate.replace("%", "").replace("+", ""))
        except ValueError:
            out["speed"] = 5
        out["permission_mode"] = self.cfg.get("permission_mode", "ask_once")
        out["free_only"] = edition.free_only(self.cfg)
        out["shared_edition"] = bool(edition.SHARED)
        out["shell_on"] = bool(edition.shell_on(self.cfg))
        out["always_allow"] = list(self.cfg.get("always_allow") or [])
        out["keys"] = self.key_status()
        out["talkKey"] = key_name(self.talk_vk)
        out["mic"] = str(getattr(self.recorder, "name", "") or "")
        out["version"] = str(getattr(edition, "VERSION", ""))
        try:
            import startup
            out["start_with_windows"] = bool(startup.enabled())
        except Exception:
            out["start_with_windows"] = False
        out["project_folders"] = list(self.cfg.get("project_folders") or [])
        out["apps"] = dict(self.cfg.get("apps") or {})
        out["custom_instructions"] = str(self.cfg.get("custom_instructions") or "")
        res = str(self.cfg.get("media_resolution", "default") or "default").strip().lower()
        out["media_resolution"] = res if res in self.MEDIA_RESOLUTIONS else "default"
        safety = str(self.cfg.get("safety_level", "default") or "default").strip().lower()
        out["safety_level"] = safety if safety in self.SAFETY_LEVELS else "default"
        try:
            out["max_output_tokens"] = max(0, min(65536, int(self.cfg.get("max_output_tokens") or 0)))
        except (TypeError, ValueError):
            out["max_output_tokens"] = 0
        try:
            out["notes"] = list(skills._load_memory())
        except Exception:
            out["notes"] = []
        try:
            out["local_ai"] = local_ai.status(self.cfg, fresh=False)
        except Exception:
            out["local_ai"] = {}
        return out

    def set_setting(self, key: str, value) -> dict:
        if key in self.BOOL_SETTINGS:
            self.cfg[key] = bool(value)
        elif key == "local_ai_model":
            m = str(value or "").strip()
            if m:
                self.cfg["local_ai_model"] = m
                brain = self.assistant.brains.get("local")
                if brain and hasattr(brain, "reset"):
                    brain.reset()
        elif key == "speed":
            self.cfg["edge_rate"] = f"{max(-50, min(50, int(value))):+d}%"
        elif key == "permission_mode" and value in self.PERMISSION_MODES:
            self.cfg[key] = value
        elif key == "custom_instructions":
            self.cfg["custom_instructions"] = str(value or "").strip()[:8000]
        elif key == "media_resolution":
            res = str(value or "default").strip().lower()
            if res in self.MEDIA_RESOLUTIONS:
                self.cfg["media_resolution"] = res
                skills.MEDIA_RESOLUTION = res
        elif key == "safety_level":
            safety = str(value or "default").strip().lower()
            if safety in self.SAFETY_LEVELS:
                self.cfg["safety_level"] = safety
        elif key == "max_output_tokens":
            try:
                tok = int(value or 0)
            except (TypeError, ValueError):
                tok = 0
            self.cfg["max_output_tokens"] = 0 if tok <= 0 else max(512, min(65536, tok))
        elif key == "free_only":
            self.cfg["model_set"] = "free" if value else "all"
            allowed = core.allowed_modes(self.cfg)
            if self.assistant.mode != "local" and self.assistant.mode not in allowed:
                fallback = next((m for m in allowed if core.has_key(m)), "local")
                self.assistant.set_mode(fallback)
        elif key == "forget_always_allow":
            self.cfg.pop("always_allow", None)
        elif key == "start_with_windows":
            try:
                import startup
                startup.set_enabled(bool(value))
            except Exception as e:
                print(f"startup: {e}")
            return self.get_settings()
        elif key == "add_folder":
            folder = str(value or "").strip()
            if not folder and self.pick_folder:
                folder = self.pick_folder(t("Pick a folder for Orbi", "Valitse kansio Orbille")) or ""
            if folder:
                folders = list(self.cfg.get("project_folders") or [])
                if all(f.lower() != folder.lower() for f in folders):
                    folders.append(folder)
                    self.cfg["project_folders"] = folders
        elif key == "remove_folder":
            folder = str(value or "")
            folders = [f for f in (self.cfg.get("project_folders") or []) if f != folder]
            self.cfg["project_folders"] = folders
        elif key == "add_app" and isinstance(value, dict):
            name = str(value.get("name", "")).strip().lower()
            target = str(value.get("target", "")).strip()
            if name and target:
                apps = dict(self.cfg.get("apps") or {})
                apps[name] = target
                self.cfg["apps"] = apps
        elif key == "remove_app":
            name = str(value or "").strip()
            apps = dict(self.cfg.get("apps") or {})
            apps.pop(name, None)
            self.cfg["apps"] = apps
        elif key == "add_note":
            note = str(value or "").strip()
            if note:
                try:
                    skills.remember(note)
                except Exception as e:
                    print(f"remember: {e}")
            return self.get_settings()
        elif key == "remove_note":
            try:
                idx = int(value)
                facts = list(skills._load_memory())
                if 0 <= idx < len(facts):
                    facts.pop(idx)
                    skills.MEMORY_FILE.write_text(__import__("json").dumps(facts, indent=2, ensure_ascii=False), encoding="utf-8")
                    skills._share_memory(facts)
            except Exception as e:
                print(f"remove_note: {e}")
            return self.get_settings()
        else:
            return self.get_settings()
        save_config(self.cfg)
        self._info_changed()
        return self.get_settings()

    def check_key(self, mode: str) -> dict:
        try:
            model = self.assistant.current_model(mode) if hasattr(self.assistant, "current_model") else ""
            ok, text = core.check_key(mode, model)
            return {"ok": bool(ok), "text": str(text)}
        except Exception as e:
            return {"ok": False, "text": str(e)}

    # ------------------------------------------------------------ Local AI (Ollama) install & status
    def local_ai_status(self, fresh: bool = True) -> dict:
        import local_ai
        return local_ai.status(self.cfg, fresh=bool(fresh))

    def install_local_ai(self, model: str = "") -> dict:
        import local_ai

        def _on_prog(st: dict):
            self.emit({"type": "local_ai", "status": st})

        def _on_done(ok: bool, _detail: str):
            self.emit({"type": "local_ai", "status": local_ai.status(self.cfg, fresh=True)})
            if ok:
                self._info_changed()

        return local_ai.install_async(self.cfg, model=str(model or ""), on_progress=_on_prog, on_done=_on_done)

    def cancel_local_ai_install(self) -> dict:
        import local_ai
        local_ai.cancel_install()
        st = local_ai.status(self.cfg, fresh=False)
        self.emit({"type": "local_ai", "status": st})
        return st

    def delete_local_ai_model(self, model: str) -> dict:
        import local_ai
        ok, text = local_ai.delete_model(str(model or ""))
        st = local_ai.status(self.cfg, fresh=True)
        self._info_changed()
        self.emit({"type": "local_ai", "status": st})
        return {"ok": ok, "text": text, "status": st}

    # ------------------------------------------------------------ API keys (Windows Credential Manager, like the Qt Settings)
    def key_status(self) -> dict:
        import keystore
        out = {}
        for mode, name in core.KEY_NAMES.items():
            try:
                v = core.api_key(mode)
            except Exception:
                v = ""
            out[mode] = {"name": core.NAMES.get(mode, mode), "has": bool(v), "masked": keystore.masked(v) if v else ""}
        return out

    def set_key(self, mode: str, value: str) -> dict:
        import keystore
        name = core.KEY_NAMES.get(mode)
        if not name:
            return self.key_status()
        value = (value or "").strip()
        if value:
            keystore.save(name, value)
        else:
            keystore.delete(name)
        self.assistant.brains.pop(mode, None)         # a new key = a new connection
        self._info_changed()
        return self.key_status()

    def capture_key(self) -> str:
        """Settings > Talk key: wait up to 6 s for the next key (or mouse button) pressed and use it."""
        if os.name != "nt" and sys.platform != "darwin":
            return ""
        end = time.time() + 6
        skip = {0x01, 0x02}                           # left / right mouse button: clicking the page itself
        while time.time() < end:
            for vk in range(3, 0xFF):
                if vk in skip or vk in (0x10, 0x11, 0x12):     # generic Shift/Ctrl/Alt: the left/right ones are caught
                    continue
                if key_down(vk):
                    self.talk_vk = vk
                    self.cfg["talk_key"] = vk
                    save_config(self.cfg)
                    self._info_changed()
                    return key_name(vk)
            time.sleep(0.02)
        return key_name(self.talk_vk)

    # ------------------------------------------------------------ quick bar
    def quick_items(self) -> list:
        import orbi_combos
        return orbi_combos.load_quick_items(self.cfg)

    def save_quick_items(self, items: list) -> list:
        import orbi_combos
        clean = []
        for it in items or []:
            cmd = str(it.get("cmd", "")).strip()
            if cmd:
                clean.append({"id": str(it.get("id") or f"q_{next(self._ids)}_{int(time.time())}"),
                              "label": str(it.get("label") or cmd)[:24], "cmd": cmd,
                              "accent": it.get("accent") if it.get("accent") in ("neutral", "lime", "amber", "cyan") else "neutral",
                              "trigger": str(it.get("trigger", ""))})
        orbi_combos.save_quick_items(self.cfg, clean)
        return self.quick_items()

    # ------------------------------------------------------------ usage page
    def usage(self) -> dict:
        import datetime as _dt
        import usage

        def _clean(val):
            if isinstance(val, _dt.datetime):
                return val.isoformat(timespec="seconds")
            if isinstance(val, _dt.date):
                return val.isoformat()
            if isinstance(val, dict):
                return {str(k): _clean(v) for k, v in val.items()}
            if isinstance(val, (list, tuple)):
                return [_clean(v) for v in val]
            return val

        out = {}
        for name, fn in (("claude", lambda: usage.summary("claude")),
                         ("claude_pro", lambda: usage.summary("claude_pro")),
                         ("pro", lambda: usage.pro_limits()),
                         ("pro_models", usage.pro_models_today),
                         ("claude_models", usage.claude_models_today),
                         ("gemini", usage.gemini_today),
                         ("gemini_reset", usage.gemini_reset_local),
                         ("antigravity", usage.antigravity_today),
                         ("opencode", usage.opencode_today)):
            try:
                out[name] = _clean(fn())
            except Exception as e:
                out[name] = {"error": str(e)}
        return out

    # ------------------------------------------------------------ Home (IKEA TRADFRI lights)
    def home_lights(self) -> dict:
        import tradfri_lights
        if not tradfri_lights.is_paired(self.cfg):
            return {"ok": False, "paired": False, "error": t("Lights are not connected yet. Connect them in the old Orbi: Settings > IKEA TRÅDFRI.",
                                                           "Valoja ei ole yhdistetty. Yhdistä ne vanhassa Orbissa: Asetukset > IKEA TRÅDFRI.")}
        res = tradfri_lights.list_raw(self.cfg)
        res["paired"] = True
        return res

    def home_control(self, action: str, target: str = "all", brightness=None) -> str:
        import tradfri_lights
        b = None if brightness in (None, "") else int(brightness)
        return tradfri_lights.control(self.cfg, action, target, b)

    def home_discover(self) -> dict:
        import tradfri_lights
        ok, text = tradfri_lights.discover()
        return {"ok": bool(ok), "text": str(text)}

    def home_pair(self, ip: str, code: str) -> dict:
        import tradfri_lights
        ok, text = tradfri_lights.pair(str(ip or "").strip(), str(code or "").strip(), self.cfg)
        if ok:
            save_config(self.cfg)
        return {"ok": bool(ok), "text": str(text)}

    # ------------------------------------------------------------ Phone Remote Server (LAN HTTP + SSE)
    def _remote_snapshot(self) -> dict:
        inf = self.info()
        inf.pop("isDev", None)
        try:
            q_items = self.quick_items()
        except Exception:
            q_items = []
        return {
            **inf,
            "status": self._last_status,
            "model_label": inf.get("modelLabel", ""),
            "messages": self._format_msgs(self._current_msgs()),
            "steps": list(self._live_steps),
            "timers": self.timers(),
            "quick": q_items,
            "queue": [str(item[0]) for item in self.queue],
            "confirm": dict(self._pending_confirm) if self._pending_confirm else None,
        }

    def _remote_set_mode(self, mode: str) -> str:
        allowed = {m["id"] for m in self.info().get("modes", [])}
        if mode not in allowed:
            return ""
        return self.set_mode(mode)

    def _remote_set_model(self, mode: str, model_id: str) -> str:
        modes = self.info().get("modes", [])
        target = next((m for m in modes if m["id"] == mode), None)
        if not target:
            return ""
        valid_ids = {mm["id"] for mm in target.get("models", [])}
        if valid_ids and model_id not in valid_ids:
            return ""
        return self.set_model(mode, model_id)

    def _emit_remote_status(self) -> None:
        self._raw_emit({"type": "remote", "status": self.remote_status()})

    def remote_status(self) -> dict:
        import remote_server
        import edition
        srv = self._remote
        pin = remote_server.ensure_pin(self.cfg)
        port = srv.actual_port() if (srv and srv.running) else int(self.cfg.get("remote_port") or remote_server.DEFAULT_PORT)
        ip = remote_server.local_ip()
        url = srv.url() if (srv and srv.running) else f"http://{ip}:{port}"
        pair_url = srv.pair_url() if (srv and srv.running) else f"{url}/#pin={pin}"
        return {
            "running": bool(srv and srv.running),
            "url": url,
            "pairUrl": pair_url,
            "ip": ip,
            "port": port,
            "pin": pin,
            "autostart": bool(self.cfg.get("remote_autostart", False)),
            "clients": srv.clients() if (srv and srv.running) else [],
            "clientCount": srv.client_count() if (srv and srv.running) else 0,
            "apiVersion": remote_server.REMOTE_API_VERSION,
            "host": getattr(srv, "host_name", "") or __import__("socket").gethostname(),
            "version": str(getattr(edition, "VERSION", "1.5.0")),
        }

    def remote_start(self, port: int | None = None) -> dict:
        import remote_server
        import edition
        if self._remote is not None and self._remote.running:
            return self.remote_status()
        pin = remote_server.ensure_pin(self.cfg)
        save_config(self.cfg)
        chosen_port = int(port if port is not None else (self.cfg.get("remote_port") or remote_server.DEFAULT_PORT))
        self._remote = remote_server.RemoteServer(
            get_state=self._remote_snapshot,
            on_send=lambda txt: self.send(txt, spoken=False),
            on_stop=self.stop,
            on_new_chat=self.new_chat,
            pin_fn=lambda: str(self.cfg.get("remote_pin") or pin),
            port=chosen_port,
            on_set_mode=self._remote_set_mode,
            on_set_model=self._remote_set_model,
            on_set_language=self.set_language,
            on_set_muted=self.set_muted,
            on_speak=self.speak_text,
            on_list_chats=lambda: self.list_chats(30),
            on_open_chat=self.open_chat,
            on_delete_chat=self.delete_chat,
            on_remove_queued=self.remove_queued,
            on_cancel_timer=self.cancel_timer,
            on_confirm=lambda cid, ok: self.answer_confirm(cid, ok, add_trusted=False),
            on_clients_changed=self._emit_remote_status,
            app_version=str(getattr(edition, "VERSION", "1.5.0")),
        )
        self._remote.start()
        st = self.remote_status()
        self._emit_remote_status()
        return st

    def remote_stop(self) -> dict:
        if self._remote is not None:
            try:
                self._remote.stop()
            except Exception as e:
                print(f"remote stop: {e}")
            self._remote = None
        st = self.remote_status()
        self._emit_remote_status()
        return st

    def remote_new_pin(self) -> dict:
        import remote_server
        remote_server.new_pin(self.cfg)
        save_config(self.cfg)
        if self._remote is not None:
            self._remote.revoke_all_sessions()
        st = self.remote_status()
        self._emit_remote_status()
        return st

    def remote_disconnect_all(self) -> dict:
        if self._remote is not None:
            self._remote.revoke_all_sessions()
        st = self.remote_status()
        self._emit_remote_status()
        return st

    # ------------------------------------------------------------ Live Model Search & Custom Models
    def search_models(self, provider: str = "gemini", query: str = "", free_only: bool = False, refresh: bool = False) -> dict:
        import model_catalog
        return model_catalog.search_models(
            provider=provider,
            query=query,
            free_only=free_only,
            refresh=refresh,
            cfg=self.cfg,
        )

    def custom_models(self) -> dict:
        import model_catalog
        res = model_catalog.get_custom_models(self.cfg)
        return dict(res) if isinstance(res, dict) else {}

    def add_custom_model(self, mode: str, model_id: str, name: str = "", desc: str = "") -> dict:
        import model_catalog
        model_catalog.add_custom_model(self.cfg, mode, model_id, name=name, desc=desc, save_fn=save_config)
        self._info_changed()
        return self.custom_models()

    def remove_custom_model(self, mode: str, model_id: str) -> dict:
        import model_catalog
        model_catalog.remove_custom_model(self.cfg, mode, model_id, save_fn=save_config)
        self._info_changed()
        return self.custom_models()

    # ------------------------------------------------------------ talk key (hold to talk, works in games too)
    def start_keys(self) -> None:
        if self._key_thread is None and (os.name == "nt" or sys.platform == "darwin") and self.recorder is not None:
            self._key_thread = threading.Thread(target=self._poll_keys, daemon=True, name="talk-key")
            self._key_thread.start()

    def close(self) -> None:
        """The window is closing: stop everything, and send nothing more to the (closing) page."""
        self._raw_emit = lambda event: None
        self.emit = lambda event: None
        self._key_stop.set()
        if self._remote is not None:
            try:
                self._remote.stop()
            except Exception:
                pass
            self._remote = None
        for step in (self.stop, lambda: self.voice and self.voice.stop(), self.assistant.shutdown):
            try:
                step()
            except Exception as e:
                print(f"close: {e}")

    def _poll_keys(self) -> None:
        was_down = False
        while not self._key_stop.wait(0.02):
            try:
                down = key_down(self.talk_vk)
            except Exception:
                return
            if down and not was_down:
                self.talk_start()
            elif not down and was_down:
                self.talk_stop()
            was_down = down

    def talk_start(self) -> None:
        if self.recorder is None:
            return
        if self.state == "speaking" and self.voice is not None:
            self.voice.stop()
        elif self.busy:
            self._state("thinking", t("Still working on the last one...", "Työstän vielä edellistä..."))
            return
        try:
            self.recorder.start()
        except Exception as e:
            self._state("error", str(e))
            return
        self.talk_started = time.time()
        self._state("listening", "")

    def talk_stop(self, has_draft: bool = False) -> None:
        if self.recorder is None or not self.recorder.recording:
            return
        if time.time() - self.talk_started < 0.4 and self._draft_heard is not None:
            self.recorder.stop()               # quick tap = send the checked text in the box
            self._state("idle", "")
            self.emit({"type": "submit_draft"})
            return
        self._state("thinking", t("Understanding...", "Tunnistan puhetta..."))
        threading.Thread(target=self._finish_recording, daemon=True).start()

    def _finish_recording(self) -> None:
        time.sleep(0.15)                       # short tail so the last word isn't cut
        audio = self.recorder.stop()
        if audio is None:
            self._state("idle", t(f"Too short - hold {key_name(self.talk_vk)} while you speak",
                                  f"Liian lyhyt - pidä {key_name(self.talk_vk)} pohjassa puhuessasi"))
            return
        try:
            from recorder import transcribe_all
            heard = transcribe_all(audio, self.cfg.get("language", "en-US"))
            text = heard[0] if heard else None
        except Exception as e:
            self._state("error", t(f"Speech service error: {e}", f"Puheentunnistuksen virhe: {e}"))
            return
        if not text:
            self._state("idle", t("Didn't catch that - try again", "En saanut selvää - yritä uudelleen"))
            return
        fixed, auto = words.apply(text, self.cfg.get("language", "en-US"))
        if self.cfg.get("review_speech", True):
            self._draft_heard, self._draft_auto = text, auto
            try:
                alts = words.alternatives(text, heard[1:]) if len(heard) > 1 else {}
            except Exception:
                alts = {}
            auto_list = [{"heard": str(h), "right": str(r)} for h, r in (auto or [])]
            self._state("idle", t(f"Check the text, then Enter or tap {key_name(self.talk_vk)}",
                                  f"Tarkista teksti, sitten Enter tai napauta {key_name(self.talk_vk)}"))
            self.emit({"type": "draft", "text": fixed, "alternatives": alts, "autoFixes": auto_list})
            return
        self.send(fixed, spoken=True)

    def drop_draft(self) -> None:
        self._draft_heard = None
