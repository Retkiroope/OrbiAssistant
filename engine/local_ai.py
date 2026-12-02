"""Optional Local AI powered by Ollama (100% local on 127.0.0.1:11434, zero cloud tokens).

Zero third-party Python dependencies (uses stdlib urllib.request) so it works everywhere.

Powers two capabilities when the user opts in (default OFF):
1. Smart Local Command Router: understands natural / colloquial PC, timer, media, app,
   and smart-home requests that rigid regexes in fast_commands.py don't catch, without
   spending cloud quota or waiting for a slow cloud CLI.
2. Offline Local AI Brain ("local" mode): upgrades Orbi Tools into a full conversational
   local AI assistant with access to Orbi's PC tools.

Also provides a one-click installer/downloader used by both the installer scripts and
Orbi's Settings -> AI & PC -> Local AI panel.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

import edition
import lang
import skills
import steps as step_text
from lang import t

OLLAMA_HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:3b"

# Recommended small local models (ordered best default first)
MODELS: list[tuple[str, str, str]] = [
    ("qwen2.5:3b", "Qwen 2.5 3B", "Balanced & smart (~1.9 GB, recommended)"),
    ("qwen3:4b", "Qwen 3 4B", "Newer smart & fast reasoning (~2.5 GB)"),
    ("gemma4:e4b", "Gemma 4 E4B", "Newest Google local multimodal model (~3.6 GB)"),
    ("qwen2.5:1.5b", "Qwen 2.5 1.5B", "Fastest & lightest (~1.0 GB, low RAM)"),
    ("qwen2.5:7b", "Qwen 2.5 7B", "Smartest local (~4.7 GB, 8+ GB RAM)"),
    ("llama3.2:3b", "Llama 3.2 3B", "Fast everyday chat & commands (~2.0 GB)"),
    ("gemma3:4b", "Gemma 3 4B", "Google local model (~3.3 GB)"),
]

MODEL_NAMES: dict[str, str] = {m[0]: m[1] for m in MODELS}

# Tools safe for the fast smart-router (never shell, never file deletion/overwrite)
ROUTER_TOOLS = (
    "open_app",
    "close_app",
    "open_website",
    "web_search_in_browser",
    "play_on_youtube",
    "open_folder",
    "set_volume",
    "media_control",
    "get_datetime",
    "system_status",
    "take_screenshot",
    "set_timer",
    "get_timers",
    "cancel_timers",
    "add_timer_checkpoint",
    "schedule_action",
    "remember",
    "recall",
    "forget",
    "ikea_lights",
    "clipboard",
    "show_desktop",
    "empty_recycle_bin",
    "window_action",
    "list_ahk_scripts",
    "run_ahk_script",
    "power",
    "orbi_control",
    "ui_action",
)

# Prompts clearly meant for coding/creation/research/writing/files skip the smart router immediately (0 ms delay)
_SKIP_ROUTER_RE = re.compile(
    r"\b(code|coding|python|javascript|typescript|react|html|css|sql|regex|debug|refactor|function|class|"
    r"compile|error|exception|stack\s*trace|git|github|commit|project|repo|repository|"
    r"file|files|snake|game|website|webpage|script|program|algorithm|"
    r"build\s+(?:a|an|me|the)?|create\s+(?:a|an|me|the)?|generate\s+(?:a|an|me|the)?|"
    r"write\s+(?:an?\s+)?(?:essay|story|email|letter|poem|code|script|article|report|function|class)|"
    r"explain|summarize|translate|compare|difference\s+between|fix\s+(?:the|this|my)|"
    r"what\s+is\s+(?:a|an|the)\s+(?!time|date|volume|ip|clipboard|battery|cpu|ram|disk|storage)|"
    r"koodaa|koodi|peli|tiedosto|tiedostot|korjaa\s+bugi|selitä|käännä|kirjoita\s+(?:tarina|sähköposti|artikkeli|koodi))\b",
    re.I,
)

# 0-ms positive-intent gate: only wake up local Ollama router when the message actually hints at a PC / Orbi / home tool
_LOCAL_CMD_HINT_RE = re.compile(
    r"\b(loud|louder|quiet|quieter|volume|sound|audio|mute|unmute|music|song|track|pause|resume|skip|next|prev|previous|stop|"
    r"youtube|spotify|vlc|chrome|firefox|edge|brave|discord|steam|notepad|calculator|calc|browser|explorer|terminal|cmd|powershell|vscode|whatsapp|telegram|slack|teams|outlook|word|excel|"
    r"timer|timers|alarm|remind|countdown|minutes?|mins?|seconds?|secs?|hours?|hrs?|"
    r"open|launch|start|close|kill|quit|exit|minimize|maximize|restore|focus|desktop|window|windows|folder|downloads|documents|pictures|videos|"
    r"screenshot|screen\s*shot|clipboard|copy|paste|recycle\s*bin|lock|sleep|shutdown|shut\s*down|restart|reboot|"
    r"battery|cpu|ram|disk|storage|memory|time|date|google|search|ahk|autohotkey|"
    r"light|lights|lamp|lamps|dim|bright|brighten|brightness|dark|ikea|tradfri|"
    r"remember|forget|recall|note|notes|"
    r"orbi|settings|chats|usage|steps|pin|unpin|popup|voice|finnish|english|switch|new\s+chat|fresh\s+chat|"
    r"kovaa|kovemmalle|hiljemmalle|hiljaa|ääni|äänenvoimakkuus|volyymi|mykist\w*|musiikki|biisi|tauko|seuraava|edellinen|"
    r"ajastin\w*|muistuta|minuut\w*|sekunt\w*|tunt\w*|"
    r"avaa|sulje|käynnistä|pienennä|suurenna|palauta|työpöytä|ikkuna|kansio|lataukset|kuvat|videot|"
    r"kuvakaappaus|leikepöytä|roskakori|lukitse|lepotila|sammuta|akku|levytila|kello|päivä|googlaa|hae|"
    r"valo\w*|lamppu\w*|himmen\w*|kirkast\w*|pimeä|"
    r"muista|unohda|muistiinpano\w*|"
    r"asetukset|keskustelut|käyttö|vaiheet|kiinnitä|irrota|pikaikkuna|suome\w*|englanti\w*|vaihda|uusi\s+keskustelu)\b",
    re.I,
)

# Conversational follow-ups during an active cloud AI chat must stay with the active cloud model (0 ms)
_FOLLOWUP_RE = re.compile(
    r"^\s*(where|why|how|who|when|which|did\s+you|does|is\s+it|are\s+they|can\s+you\s+explain|tell\s+me\s+more|show\s+me|what\s+did)\b"
    r"|\b(where\s+is|fix\s+it|run\s+it|change\s+it|update\s+it|save\s+it|send\s+it|make\s+it\s+(?:better|faster|bigger|smaller|simpler))\b",
    re.I,
)

# Short-lived probe cache so cloud prompts aren't slowed down when Ollama is stopped
_probe_cache: dict = {"at": 0.0, "running": False, "models": []}
_probe_lock = threading.Lock()

# Singleton background installer state
_install_lock = threading.Lock()
_install_cancel = threading.Event()
_install_state: dict = {
    "installing": False,
    "stage": "",
    "progress": 0,
    "message": "",
    "error": "",
    "model": "",
}
_install_proc: subprocess.Popen | None = None


def _no_window_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _http_json(method: str, url: str, body: dict | None = None, timeout: float = 15.0) -> tuple[int, dict, str]:
    """Perform a localhost JSON HTTP request using Python stdlib only."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            status_code = getattr(resp, "status", 200)
            try:
                parsed = json.loads(raw) if raw.strip() else {}
            except ValueError:
                parsed = {}
            return status_code, (parsed if isinstance(parsed, dict) else {}), raw
    except urllib.error.HTTPError as e:
        raw = ""
        try:
            raw = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        try:
            parsed = json.loads(raw) if raw.strip() else {}
        except ValueError:
            parsed = {}
        return e.code, (parsed if isinstance(parsed, dict) else {}), raw


def selected_model(cfg: dict | None = None) -> str:
    m = str((cfg or {}).get("local_ai_model") or DEFAULT_MODEL).strip()
    return m or DEFAULT_MODEL


def is_enabled(cfg: dict | None = None) -> bool:
    return bool((cfg or {}).get("local_ai_enabled", False))


def router_enabled(cfg: dict | None = None) -> bool:
    c = cfg or {}
    return bool(c.get("local_ai_enabled", False)) and bool(c.get("local_ai_router", True))


def model_display_name(model_id: str) -> str:
    tag = (model_id or "").strip()
    if tag.startswith("local:"):
        tag = tag[6:]
    if tag in ("", "orbi-tools"):
        return t("Orbi Tools (instant)", "Orbi Tools (heti)")
    if tag in MODEL_NAMES:
        return f"{MODEL_NAMES[tag]} (Local AI)"
    base = tag.split(":", 1)[0]
    for k, name in MODEL_NAMES.items():
        if k.split(":", 1)[0] == base and tag == f"{base}:latest":
            return f"{name} (Local AI)"
    return f"{tag} (Local AI)"


def find_ollama() -> str | None:
    """Locate the Ollama CLI binary on Windows, macOS, or Linux."""
    hit = shutil.which("ollama")
    if hit:
        return hit
    cands: list[Path] = []
    if os.name == "nt":
        la = os.environ.get("LOCALAPPDATA", "")
        pf = os.environ.get("ProgramFiles", "")
        home = Path.home()
        if la:
            cands.append(Path(la) / "Programs" / "Ollama" / "ollama.exe")
        if pf:
            cands.append(Path(pf) / "Ollama" / "ollama.exe")
        cands.append(home / "AppData" / "Local" / "Programs" / "Ollama" / "ollama.exe")
    elif sys.platform == "darwin":
        cands.extend([
            Path("/usr/local/bin/ollama"),
            Path("/opt/homebrew/bin/ollama"),
            Path("/Applications/Ollama.app/Contents/Resources/ollama"),
        ])
    else:
        cands.extend([Path("/usr/local/bin/ollama"), Path("/usr/bin/ollama")])
    for p in cands:
        try:
            if p.is_file():
                return str(p)
        except OSError:
            pass
    return None


def _invalidate_probe() -> None:
    with _probe_lock:
        _probe_cache["at"] = 0.0


def probe(timeout: float = 0.6, use_cache: bool = True) -> tuple[bool, list[str]]:
    """Return (is_running, installed_model_names) from local Ollama server."""
    now = time.time()
    if use_cache:
        with _probe_lock:
            if now - _probe_cache["at"] < 4.0:
                return bool(_probe_cache["running"]), list(_probe_cache["models"])
    running = False
    models: list[str] = []
    try:
        code, data, _ = _http_json("GET", f"{OLLAMA_HOST}/api/tags", timeout=timeout)
        if code == 200:
            running = True
            for item in data.get("models") or []:
                name = str(item.get("name") or item.get("model") or "").strip()
                if name:
                    models.append(name)
    except Exception:
        running = False
    with _probe_lock:
        _probe_cache["at"] = time.time()
        _probe_cache["running"] = running
        _probe_cache["models"] = list(models)
    return running, models


def is_running(timeout: float = 0.6) -> bool:
    return probe(timeout=timeout, use_cache=False)[0]


def installed_models(timeout: float = 0.8, use_cache: bool = False) -> list[str]:
    return probe(timeout=timeout, use_cache=use_cache)[1]


def has_model(model: str, models: list[str] | None = None) -> bool:
    target = (model or "").strip().lower()
    if not target:
        return False
    avail = models if models is not None else installed_models(use_cache=True)
    for m in avail:
        ml = m.strip().lower()
        if ml == target:
            return True
        if ":" not in target and ml == f"{target}:latest":
            return True
        if target.endswith(":latest") and ml == target[:-7]:
            return True
    return False


def ensure_running(timeout: float = 8.0) -> bool:
    """Start `ollama serve` quietly in the background if Ollama is installed but not listening."""
    if is_running(timeout=0.5):
        return True
    exe = find_ollama()
    if not exe:
        return False
    try:
        subprocess.Popen(
            [exe, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=_no_window_flags(),
            start_new_session=(os.name != "nt"),
        )
    except Exception:
        return False
    deadline = time.time() + max(1.0, timeout)
    while time.time() < deadline:
        if is_running(timeout=0.5):
            _invalidate_probe()
            return True
        time.sleep(0.35)
    return False


def is_ready_mode(cfg: dict | None = None) -> bool:
    """True when Local AI is enabled and Ollama is installed (used for labels & mode display)."""
    if not is_enabled(cfg):
        return False
    return find_ollama() is not None


def available_models_for_menu(cfg: dict | None = None) -> list[tuple[str, str, str]]:
    """Model choices shown under Local AI in the top/bottom model picker when enabled."""
    if not is_enabled(cfg):
        return []
    running, avail = probe(timeout=0.5, use_cache=True)
    if not running and not find_ollama():
        return []
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for mid, name, desc in MODELS:
        if has_model(mid, avail):
            out.append((mid, name, desc))
            seen.add(mid.lower())
    for m in avail:
        if m.lower() not in seen:
            out.append((m, m, t("Installed in Ollama", "Asennettu Ollamaan")))
            seen.add(m.lower())
    if not out:
        sel = selected_model(cfg)
        out.append((sel, MODEL_NAMES.get(sel, sel), t("Local AI (Ollama)", "Paikallinen AI (Ollama)")))
    return out


def status(cfg: dict | None = None, fresh: bool = True) -> dict:
    """Snapshot for Settings -> AI & PC -> Local AI."""
    exe = find_ollama()
    running, avail = probe(timeout=0.7, use_cache=not fresh)
    sel = selected_model(cfg)
    with _install_lock:
        inst = dict(_install_state)
    return {
        "installed": exe is not None or running,
        "running": running,
        "enabled": is_enabled(cfg),
        "smart_routing": bool((cfg or {}).get("local_ai_router", True)),
        "model": sel,
        "model_ready": running and has_model(sel, avail),
        "installed_models": avail,
        "recommended": [{"id": m[0], "name": m[1], "desc": m[2]} for m in MODELS],
        "installing": bool(inst["installing"]),
        "stage": str(inst["stage"]),
        "progress": int(inst["progress"]),
        "message": str(inst["message"]),
        "error": str(inst["error"]),
    }


# ------------------------------------------------------------------ One-click installer / model manager
def _set_install(on_progress=None, **patch) -> dict:
    with _install_lock:
        _install_state.update(patch)
        snap = dict(_install_state)
    if callable(on_progress):
        try:
            on_progress(snap)
        except Exception:
            pass
    return snap


def cancel_install() -> bool:
    """Cancel an in-progress Ollama installation or model download."""
    global _install_proc
    _install_cancel.set()
    with _install_lock:
        proc = _install_proc
    if proc is not None:
        try:
            proc.terminate()
        except Exception:
            pass
    _set_install(
        installing=False,
        stage="",
        progress=0,
        message=t("Installation cancelled.", "Asennus peruutettu."),
        error="",
    )
    return True


def _install_ollama_binary(on_progress=None) -> tuple[bool, str]:
    """Install Ollama silently on Windows / macOS / Linux."""
    global _install_proc
    if find_ollama() or is_running(timeout=0.4):
        return True, ""

    if os.name == "nt":
        # 1) Try winget first (fast, official)
        winget = shutil.which("winget")
        if winget and not _install_cancel.is_set():
            _set_install(
                on_progress,
                stage="installing_ollama",
                progress=12,
                message=t("Installing Ollama via winget…", "Asennetaan Ollama (winget)…"),
            )
            try:
                proc = subprocess.Popen(
                    [
                        winget, "install", "-e", "--id", "Ollama.Ollama",
                        "--silent", "--accept-package-agreements", "--accept-source-agreements",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=_no_window_flags(),
                )
                with _install_lock:
                    _install_proc = proc
                proc.wait(timeout=300)
                with _install_lock:
                    _install_proc = None
                if find_ollama():
                    return True, ""
            except Exception:
                with _install_lock:
                    _install_proc = None

        if _install_cancel.is_set():
            return False, t("Cancelled.", "Peruutettu.")

        # 2) Fallback: download official OllamaSetup.exe and run silent install
        _set_install(
            on_progress,
            stage="installing_ollama",
            progress=15,
            message=t("Downloading Ollama installer…", "Ladataan Ollama-asennusohjelmaa…"),
        )
        setup_path = Path(tempfile.gettempdir()) / "OllamaSetup.exe"
        try:
            req = urllib.request.Request(
                "https://ollama.com/download/OllamaSetup.exe",
                headers={"User-Agent": "Orbi-Desktop"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                with open(setup_path, "wb") as f:
                    while True:
                        if _install_cancel.is_set():
                            return False, t("Cancelled.", "Peruutettu.")
                        chunk = resp.read(1024 * 256)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if total > 0:
                            pct = 15 + int((done / total) * 20)
                            _set_install(
                                on_progress,
                                progress=min(35, pct),
                                message=t(
                                    f"Downloading Ollama ({done // (1024 * 1024)} MB)…",
                                    f"Ladataan Ollamaa ({done // (1024 * 1024)} Mt)…",
                                ),
                            )
            _set_install(
                on_progress,
                stage="installing_ollama",
                progress=38,
                message=t("Running silent Ollama setup…", "Asennetaan Ollamaa…"),
            )
            proc = subprocess.Popen(
                [str(setup_path), "/VERYSILENT", "/NORESTART"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_no_window_flags(),
            )
            with _install_lock:
                _install_proc = proc
            proc.wait(timeout=300)
            with _install_lock:
                _install_proc = None
        except Exception as e:
            with _install_lock:
                _install_proc = None
            return False, t(f"Ollama install failed: {e}", f"Ollaman asennus epäonnistui: {e}")
        finally:
            try:
                setup_path.unlink(missing_ok=True)
            except OSError:
                pass
        if find_ollama() or is_running(timeout=1.0):
            return True, ""
        return False, t(
            "Ollama didn't finish installing. You can install it manually from ollama.com/download and click Refresh.",
            "Ollaman asennus ei valmistunut. Voit asentaa sen osoitteesta ollama.com/download ja klikata Päivitä.",
        )

    # macOS / Linux
    brew = shutil.which("brew") if sys.platform == "darwin" else None
    if brew:
        _set_install(
            on_progress,
            stage="installing_ollama",
            progress=20,
            message=t("Installing Ollama via Homebrew…", "Asennetaan Ollama (Homebrew)…"),
        )
        try:
            subprocess.run([brew, "install", "ollama"], check=False, timeout=300)
            if find_ollama():
                return True, ""
        except Exception:
            pass
    return False, t(
        "Install Ollama from ollama.com/download, then click Refresh here.",
        "Asenna Ollama osoitteesta ollama.com/download ja klikkaa sitten Päivitä.",
    )


def _pull_model(model: str, on_progress=None) -> tuple[bool, str]:
    """Stream model download via Ollama's local HTTP API with live percentage updates."""
    _set_install(
        on_progress,
        stage="pulling_model",
        progress=45,
        message=t(f"Downloading {model}…", f"Ladataan mallia {model}…"),
    )
    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/pull",
        data=json.dumps({"name": model, "stream": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            last_pct = 45
            for raw_bytes in resp:
                if _install_cancel.is_set():
                    return False, t("Cancelled.", "Peruutettu.")
                raw_line = raw_bytes.decode("utf-8", errors="replace").strip()
                if not raw_line:
                    continue
                try:
                    ev = json.loads(raw_line)
                except ValueError:
                    continue
                if ev.get("error"):
                    return False, str(ev["error"])
                st = str(ev.get("status") or "")
                total = int(ev.get("total") or 0)
                completed = int(ev.get("completed") or 0)
                if total > 0:
                    frac = min(1.0, max(0.0, completed / total))
                    pct = 45 + int(frac * 53)
                    if pct != last_pct:
                        last_pct = pct
                        mb_done = completed / (1024 * 1024)
                        mb_tot = total / (1024 * 1024)
                        _set_install(
                            on_progress,
                            progress=min(98, pct),
                            message=t(
                                f"Downloading {model}: {int(frac * 100)}% ({mb_done:.0f}/{mb_tot:.0f} MB)",
                                f"Ladataan {model}: {int(frac * 100)}% ({mb_done:.0f}/{mb_tot:.0f} Mt)",
                            ),
                        )
                elif st:
                    _set_install(on_progress, message=f"{model}: {st}")
        _invalidate_probe()
        return True, ""
    except urllib.error.HTTPError as e:
        return False, f"Ollama HTTP {e.code}"
    except Exception as e:
        return False, t(f"Model download failed: {e}", f"Mallin lataus epäonnistui: {e}")


def install_async(
    cfg: dict,
    model: str = "",
    on_progress: Callable[[dict], None] | None = None,
    on_done: Callable[[bool, str], None] | None = None,
) -> dict:
    """Install Ollama (if needed), start it, pull the chosen model, and enable Local AI."""
    target = (model or selected_model(cfg)).strip() or DEFAULT_MODEL
    with _install_lock:
        if _install_state["installing"]:
            return status(cfg, fresh=False)
        _install_cancel.clear()
        _install_state.update({
            "installing": True,
            "stage": "starting",
            "progress": 5,
            "message": t("Preparing Local AI setup…", "Valmistellaan paikallisen tekoälyn asennusta…"),
            "error": "",
            "model": target,
        })

    def _emit_snap(_snap=None):
        if callable(on_progress):
            on_progress(status(cfg, fresh=False))

    def _worker():
        try:
            _emit_snap()
            ok, err = _install_ollama_binary(_emit_snap)
            if not ok:
                _set_install(_emit_snap, installing=False, stage="error", error=err, message=err)
                if callable(on_done):
                    on_done(False, err)
                return

            if _install_cancel.is_set():
                return

            _set_install(
                _emit_snap,
                stage="starting",
                progress=42,
                message=t("Starting local Ollama service…", "Käynnistetään paikallinen Ollama-palvelu…"),
            )
            if not ensure_running(timeout=18.0):
                err = t(
                    "Ollama installed, but the local service didn't start yet. Start Ollama once and click Refresh.",
                    "Ollama asennettiin, mutta palvelu ei käynnistynyt vielä. Käynnistä Ollama kerran ja klikkaa Päivitä.",
                )
                _set_install(_emit_snap, installing=False, stage="error", error=err, message=err)
                if callable(on_done):
                    on_done(False, err)
                return

            if not has_model(target, installed_models(use_cache=False)):
                ok, err = _pull_model(target, _emit_snap)
                if not ok:
                    if not _install_cancel.is_set():
                        _set_install(_emit_snap, installing=False, stage="error", error=err, message=err)
                    if callable(on_done):
                        on_done(False, err)
                    return

            # Success: enable Local AI in config
            cfg["local_ai_enabled"] = True
            cfg["local_ai_model"] = target
            cfg.setdefault("local_ai_router", True)
            try:
                import core
                core.save_config(cfg)
            except Exception:
                pass
            _invalidate_probe()
            _set_install(
                _emit_snap,
                installing=False,
                stage="done",
                progress=100,
                message=t(f"Local AI ready ({target})!", f"Paikallinen AI valmis ({target})!"),
                error="",
            )
            if callable(on_done):
                on_done(True, target)
        except Exception as e:
            err = str(e)
            _set_install(_emit_snap, installing=False, stage="error", error=err, message=err)
            if callable(on_done):
                on_done(False, err)

    threading.Thread(target=_worker, daemon=True, name="local-ai-install").start()
    return status(cfg, fresh=False)


def delete_model(model: str) -> tuple[bool, str]:
    """Delete a downloaded model from Ollama to free disk space."""
    target = (model or "").strip()
    if not target:
        return False, "No model specified."
    try:
        code, _, raw = _http_json("DELETE", f"{OLLAMA_HOST}/api/delete", {"name": target}, timeout=15)
        _invalidate_probe()
        if code in (200, 204):
            return True, t(f"Removed {target}.", f"Poistettu {target}.")
        return False, f"HTTP {code}: {raw[:120]}"
    except Exception as e:
        return False, str(e)


# ------------------------------------------------------------------ Smart Local Command Router
def _has_local_cmd_hint(text: str, cfg: dict | None = None) -> bool:
    """Fast 0-ms positive-intent check: True only if message hints at an Orbi Tool or custom app/site."""
    if _LOCAL_CMD_HINT_RE.search(text):
        return True
    low = text.lower()
    c = cfg or {}
    for bucket in (c.get("app_aliases"), c.get("apps"), c.get("website_aliases")):
        if isinstance(bucket, dict):
            for k in bucket.keys():
                ks = str(k or "").strip().lower()
                if len(ks) >= 2 and ks in low:
                    return True
    return False


def should_route(text: str, cfg: dict | None = None, in_chat: bool = False) -> bool:
    """Fast 0-ms gate deciding if a message is worth sending to the local smart router."""
    if not router_enabled(cfg):
        return False
    s = (text or "").strip()
    if not s or "\n" in s or len(s) > 220 or len(s.split()) > 32:
        return False
    if _SKIP_ROUTER_RE.search(s):
        return False
    if in_chat and _FOLLOWUP_RE.search(s):
        return False
    if not _has_local_cmd_hint(s, cfg):
        return False
    running, avail = probe(timeout=0.35, use_cache=True)
    if not running:
        return False
    return has_model(selected_model(cfg), avail)


def _router_system_prompt(cfg: dict) -> str:
    apps = sorted(set(list((cfg.get("app_aliases") or {}).keys()) + list((cfg.get("apps") or {}).keys())))[:20]
    sites = sorted((cfg.get("website_aliases") or {}).keys())[:15]
    has_lights = not edition.SIMPLE
    tools_desc = [
        'open_app(name) - launch desktop app (e.g. chrome, spotify, discord, notepad, calculator, settings)',
        'close_app(name) - close a running app',
        'open_website(site) - open website or URL',
        'web_search_in_browser(query) - open Google search in browser',
        'play_on_youtube(query) - search/play song or video on YouTube',
        'open_folder(folder) - open downloads/documents/desktop/pictures/music/videos or path',
        'set_volume(action="set"|"up"|"down"|"mute"|"unmute"|"get", level=0..100) - PC sound volume',
        'media_control(action="play_pause"|"next"|"previous"|"stop") - music/video playback',
        'get_datetime() - current local date and time',
        'system_status() - CPU, RAM, disk, battery status',
        'take_screenshot() - save a screenshot',
        'set_timer(seconds, label="") - countdown timer/reminder (convert minutes/hours to integer seconds!)',
        'get_timers() - check active timers',
        'cancel_timers(label="") - cancel active timers',
        'schedule_action(seconds, action_text) - run a PC action after a delay in seconds',
        'remember(fact) / recall() / forget(fact) - saved user notes',
        'clipboard(action="get"|"set"|"clear", text="") - clipboard',
        'show_desktop() - minimize all windows',
        'empty_recycle_bin() - empty Windows Recycle Bin',
        'window_action(action="list"|"focus"|"minimize"|"maximize"|"restore", title="") - manage desktop windows',
        'list_ahk_scripts() / run_ahk_script(name) - list or run user AutoHotkey scripts',
        'power(action="lock"|"sleep"|"restart"|"shutdown"|"cancel_shutdown") - PC power',
        'orbi_control(action, value="") - control Orbi itself! Actions: '
        '"settings"|"settings_ai"|"settings_voice"|"settings_quick"|"chats"|"usage"|"steps"|"close_panel"|'
        '"pin"|"unpin"|"popup"|"close_popup"|"minimize"|"mute_voice"|"unmute_voice"|"new_chat"|'
        '"set_language" (value="en"|"fi")|"switch_mode" (value="local"|"antigravity"|"claude_pro"|"claude"|"gemini"|"openrouter"|"opencode")|"exit"'
        + ('|"home"' if has_lights else ''),
    ]
    if has_lights:
        tools_desc.append('ikea_lights(action="list"|"on"|"off"|"toggle", target="all"|<room/lamp>, brightness=0..100)')
    extra = ""
    if apps:
        extra += f"\nUser custom apps: {', '.join(apps)}"
    if sites:
        extra += f"\nUser saved sites: {', '.join(sites)}"
    reply_lang = "Finnish" if lang.is_fi(cfg) else "English"
    return (
        "You are Orbi's fast local command controller. Understand natural English and Finnish phrasing.\n"
        "Decide whether the user's message is a direct PC command OR a command to Orbi itself (settings, panels, "
        "voice mute, pin/popup/minimize window, new chat, switching language EN/FI, switching AI mode, quitting Orbi, "
        "timers, volume, media, apps, websites, windows, screenshots, smart lights) that can be fulfilled completely "
        "by calling 1 to 4 tools from the list below.\n"
        "Available tools:\n- " + "\n- ".join(tools_desc) + extra + "\n\n"
        "Rules:\n"
        "1. If the user wants one or more of these PC or Orbi actions (even phrased casually, like 'too loud in here' -> "
        "set_volume down, 'pull pizza in 15 mins' -> set_timer 900 label='pizza', 'switch to Finnish' -> "
        "orbi_control action='set_language' value='fi', 'open your settings' -> orbi_control action='settings', "
        "'start fresh chat' -> orbi_control action='new_chat', 'use gemini' -> orbi_control action='switch_mode' value='gemini'), "
        'output STRICT JSON: {"route":"tools","actions":[{"tool":"...","args":{...}}],"reply":""}.\n'
        "2. If the user is asking a general knowledge question, coding, writing, chatting, asking about what is on screen, "
        'or needs web info/reasoning beyond these tools, output STRICT JSON: {"route":"ai","actions":[],"reply":""}.\n'
        f"3. Never invent tool names. Only output valid JSON. Reply language if needed: {reply_lang}."
    )


def _extract_json_object(raw: str) -> dict | None:
    s = (raw or "").strip()
    if not s:
        return None
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


_MODE_ALIASES: dict[str, str] = {
    "local": "local",
    "local ai": "local",
    "local_ai": "local",
    "ollama": "local",
    "orbi tools": "local",
    "antigravity": "antigravity",
    "agy": "antigravity",
    "claude pro": "claude_pro",
    "claude_pro": "claude_pro",
    "pro": "claude_pro",
    "claude": "claude",
    "claude api": "claude",
    "gemini": "gemini",
    "openrouter": "openrouter",
    "open router": "openrouter",
    "opencode": "opencode",
    "open code": "opencode",
}

_UI_ACTION_REPLIES: dict[str, tuple[str, str]] = {
    "settings": ("Opened Orbi settings.", "Avasin Orbin asetukset."),
    "settings_ai": ("Opened AI & PC settings.", "Avasin AI & PC -asetukset."),
    "settings_voice": ("Opened Voice settings.", "Avasin ääniasetukset."),
    "settings_quick": ("Opened Quick Bar settings.", "Avasin pikapalkin asetukset."),
    "chats": ("Opened Chats.", "Avasin keskustelut."),
    "usage": ("Opened Usage.", "Avasin käyttötiedot."),
    "steps": ("Opened Steps.", "Avasin vaiheet."),
    "home": ("Opened Home controls.", "Avasin kodin hallinnan."),
    "close_panel": ("Closed the side panel.", "Suljin sivupaneelin."),
    "pin": ("Pinned Orbi on top.", "Orbi kiinnitetty päällimmäiseksi."),
    "unpin": ("Unpinned Orbi.", "Orbin kiinnitys poistettu."),
    "popup": ("Opened Orbi popup.", "Avasin Orbi-pikaikkunan."),
    "close_popup": ("Returned to the main Orbi window.", "Palattiin Orbin pääikkunaan."),
    "minimize": ("Minimized Orbi.", "Pienensin Orbin."),
    "mute_voice": ("Orbi voice muted.", "Orbin ääni mykistetty."),
    "unmute_voice": ("Orbi voice enabled.", "Orbin ääni päällä."),
}


def _execute_orbi_control(
    args: dict,
    cfg: dict,
    ui_action=None,
    assistant=None,
    source_text: str = "",
) -> tuple[str | None, bool]:
    """Execute a command targeting Orbi itself. Returns (reply_text, is_exit)."""
    act = str((args or {}).get("action") or "").strip().lower().replace("-", "_").replace(" ", "_")
    val = str((args or {}).get("value") or (args or {}).get("mode") or (args or {}).get("language") or "").strip()

    if act in ("exit", "quit", "close_orbi", "close_app"):
        return t("Closing Orbi.", "Suljetaan Orbi."), True

    if act == "new_chat":
        if assistant is not None:
            assistant.new_chat()
        if callable(ui_action):
            ui_action("new_chat")
        return t("New chat started.", "Uusi keskustelu aloitettu."), False

    if act in ("set_language", "language", "switch_language"):
        low_v = val.lower()
        code = "fi" if low_v.startswith(("fi", "suom")) else ("en" if low_v.startswith(("en", "engl")) else "")
        if not code:
            return None, False
        if assistant is not None:
            return assistant.set_language(code), False
        lang.apply(cfg, code)
        return t("Language: English.", "Kieli: suomi."), False

    if act in ("switch_mode", "set_mode", "mode"):
        target = _MODE_ALIASES.get(val.lower(), "")
        if not target:
            return None, False
        # Never allow a hallucinated mode switch mid-conversation unless user explicitly asked to switch/use a model
        if source_text:
            low_src = source_text.lower()
            explicit = any(
                w in low_src
                for w in (
                    "switch", "change", "use ", "mode", "model", "vaihda", "käytä", "tila", "malli",
                    "gemini", "claude", "opus", "sonnet", "haiku", "antigravity", "agy", "openrouter",
                    "opencode", "local", "ollama", "orbi tools",
                )
            )
            if not explicit:
                return None, False
        import core
        allowed = set(core.allowed_modes(cfg)) | {"local"}
        if target not in allowed:
            return t(f"{target} mode is not enabled in this edition.", f"{target}-tila ei ole käytössä tässä versiossa."), False
        if assistant is not None:
            return assistant.set_mode(target), False
        return t(f"Switched to {target}.", f"Vaihdettu tilaan {target}."), False

    if act == "home" and edition.SIMPLE:
        return None, False

    if act in _UI_ACTION_REPLIES:
        if callable(ui_action):
            ui_action(act)
        en, fi = _UI_ACTION_REPLIES[act]
        return t(en, fi), False

    return None, False


def _coerce_tool_args(args: dict) -> dict:
    clean_args = dict(args) if isinstance(args, dict) else {}
    for int_k in ("seconds", "seconds_left", "level", "brightness"):
        if int_k in clean_args and isinstance(clean_args[int_k], (str, float)):
            try:
                clean_args[int_k] = int(round(float(str(clean_args[int_k]).strip())))
            except ValueError:
                pass
    return clean_args


def _execute_router_action(
    tool: str,
    args: dict,
    cfg: dict,
    ui_action=None,
    assistant=None,
    source_text: str = "",
) -> tuple[str | None, bool]:
    """Execute one whitelisted router tool safely. Returns (output_text, is_exit)."""
    if tool not in ROUTER_TOOLS:
        return None, False
    if tool == "ikea_lights" and edition.SIMPLE:
        return None, False
    if tool in ("orbi_control", "ui_action"):
        return _execute_orbi_control(args, cfg, ui_action=ui_action, assistant=assistant, source_text=source_text)
    if tool not in skills.TOOLS:
        return None, False
    clean_args = _coerce_tool_args(args)
    if tool == "open_folder" and not str(clean_args.get("folder") or "").strip():
        return None, False
    if tool in ("open_app", "close_app") and not str(clean_args.get("name") or "").strip():
        return None, False
    return skills.run_tool(tool, clean_args), False


def route_command_ex(
    text: str,
    cfg: dict,
    ui_action=None,
    assistant=None,
    on_step=None,
    on_step_event=None,
    on_tool=None,
    in_chat: bool = False,
    timeout: float = 4.5,
) -> tuple[str, str | None]:
    """Use the local Ollama model to execute PC & Orbi tools for natural phrasing.

    Returns (status, reply):
      - ("skip", None): smart local routing is off, Ollama not ready, or message doesn't match PC/Orbi command hints.
      - ("error", None): Ollama timed out/failed or returned invalid JSON.
      - ("ai", None): Local AI deliberately decided this belongs to conversational AI (no Orbi tool needed).
      - ("exit", None): Local AI executed orbi_control(action="exit").
      - ("handled", reply): Local AI executed 1..4 Orbi Tools and produced a reply.
    """
    if not should_route(text, cfg, in_chat=in_chat):
        return "skip", None
    model = selected_model(cfg)
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "keep_alive": "10m",
        "options": {"temperature": 0.0, "num_predict": 120},
        "messages": [
            {"role": "system", "content": _router_system_prompt(cfg)},
            {"role": "user", "content": text.strip()},
        ],
    }
    try:
        code, data, _ = _http_json("POST", f"{OLLAMA_HOST}/api/chat", payload, timeout=timeout)
        if code != 200:
            return "error", None
        content = (data.get("message") or {}).get("content") or ""
    except Exception:
        return "error", None

    parsed = _extract_json_object(content)
    if not parsed:
        return "error", None
    if parsed.get("route") != "tools":
        return "ai", None
    actions = parsed.get("actions")
    if not isinstance(actions, list) or not (1 <= len(actions) <= 4):
        return "ai", None

    valid_actions: list[tuple[str, dict]] = []
    for item in actions:
        if not isinstance(item, dict):
            return "ai", None
        tname = str(item.get("tool") or "").strip()
        targs = item.get("args") if isinstance(item.get("args"), dict) else {}
        if tname not in ROUTER_TOOLS:
            return "ai", None
        if tname == "ikea_lights" and edition.SIMPLE:
            return "ai", None
        if tname not in ("orbi_control", "ui_action") and tname not in skills.TOOLS:
            return "ai", None
        valid_actions.append((tname, targs))

    class _Shim:
        pass

    shim = _Shim()
    shim.on_step = on_step
    shim.on_step_event = on_step_event
    shim.on_tool = on_tool

    outputs: list[str] = []
    exit_requested = False
    for tname, targs in valid_actions:
        box = {"exit": False}

        def _run_one(n=tname, a=targs, b=box):
            res_text, is_exit = _execute_router_action(
                n, a, cfg, ui_action=ui_action, assistant=assistant, source_text=text
            )
            b["exit"] = is_exit
            return res_text or ""

        res = step_text.run_api_tool_step(shim, tname, targs, _run_one)
        if box["exit"]:
            exit_requested = True
        if res:
            outputs.append(str(res))

    if exit_requested:
        if callable(on_step_event):
            on_step_event({"type": "done", "name": "", "desc": "Completed", "duration": 0.0})
        return "exit", None
    if not outputs:
        return "ai", None
    if callable(on_step_event):
        on_step_event({"type": "done", "name": "", "desc": "Completed", "duration": 0.0})
    return "handled", " ".join(outputs)


def route_command(
    text: str,
    cfg: dict,
    ui_action=None,
    assistant=None,
    on_step=None,
    on_step_event=None,
    on_tool=None,
) -> str | None:
    """Backwards-compatible wrapper around route_command_ex returning reply text or None."""
    st, reply = route_command_ex(
        text,
        cfg,
        ui_action=ui_action,
        assistant=assistant,
        on_step=on_step,
        on_step_event=on_step_event,
        on_tool=on_tool,
    )
    return reply if st == "handled" else None


# ------------------------------------------------------------------ Full Local AI Brain (Offline Mode)
def _orbi_control_tool_schema() -> dict:
    actions = [
        "settings", "settings_ai", "settings_voice", "settings_quick",
        "chats", "usage", "steps", "close_panel",
        "pin", "unpin", "popup", "close_popup", "minimize",
        "mute_voice", "unmute_voice", "new_chat", "set_language", "switch_mode", "exit",
    ]
    if not edition.SIMPLE:
        actions.insert(7, "home")
    return {
        "type": "function",
        "function": {
            "name": "orbi_control",
            "description": (
                "Control Orbi itself: open Settings/Chats/Usage/Steps/Home panels, mute/unmute Orbi's voice, "
                "pin/unpin or minimize/popup Orbi window, start a new chat, switch Orbi language (en/fi), "
                "switch Orbi's AI mode, or close/quit Orbi."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": actions},
                    "value": {
                        "type": "string",
                        "description": "Optional value: 'en' or 'fi' for set_language; AI mode name (e.g. 'gemini', 'antigravity', 'openrouter', 'claude_pro', 'local') for switch_mode.",
                    },
                },
                "required": ["action"],
            },
        },
    }


def _ollama_tools() -> list[dict]:
    """Convert Orbi's skills.TOOLS (excluding vision-only look_at_screen) + orbi_control to Ollama tool schemas."""
    out = [_orbi_control_tool_schema()]
    for name, (_, desc, schema) in skills.TOOLS.items():
        if name in ("look_at_screen", "mouse_action", "keyboard_action", "uia_tree", "uia_action"):
            continue
        out.append({
            "type": "function",
            "function": {
                "name": name,
                "description": desc,
                "parameters": schema,
            },
        })
    return out


class LocalBrain:
    """Conversational + tool-using local AI brain backed by Ollama on 127.0.0.1:11434."""

    MAX_TOOL_ROUNDS = 6

    def __init__(self, cfg: dict, assistant=None):
        self.cfg = cfg
        self.assistant = assistant
        self.messages: list[dict] = []
        self.last_used = time.time()
        self.last_model = f"local:{selected_model(cfg)}"
        self.on_tool = None
        self.on_usage = None
        self.on_warn = None
        self.on_step = None
        self.on_step_event = None
        self.on_confirm = None
        self.on_ui_action = None
        self.on_text = None
        self.exit_requested = False
        self._stop_flag = False

    def reset(self) -> None:
        self.messages = []
        self.last_used = time.time()

    def stop(self) -> None:
        self._stop_flag = True

    def _system_prompt(self, model: str) -> str:
        from brain_smart import ENGLISH, FINNISH, SYSTEM, VISION_NO, WEB_NO
        language = FINNISH if lang.is_fi(self.cfg) else ENGLISH
        base = SYSTEM.format(
            model=model_display_name(model),
            maker="Local Ollama",
            vision=VISION_NO,
            web=WEB_NO,
            language=language,
            memory=skills.recall(),
        )
        return (
            base
            + "\nCRITICAL RULE FOR ORBI TOOLS: Whenever an Orbi Tool exists for the user's request "
            "(set_timer, cancel_timers, get_timers, set_volume, media_control, open_app, close_app, "
            "open_website, play_on_youtube, open_folder, take_screenshot, system_status, ikea_lights, "
            "clipboard, show_desktop, window_action, power, remember/recall/forget, or orbi_control), "
            "you MUST call that tool to perform the action! NEVER pretend or claim in plain text that you "
            "set a timer, changed volume, opened an app, or ran an action without actually calling the tool. "
            "Only answer directly in plain text when no Orbi Tool applies."
        )

    def _call_ollama(self, payload: dict) -> dict:
        code, data, raw = _http_json("POST", f"{OLLAMA_HOST}/api/chat", payload, timeout=180.0)
        if code != 200:
            raise RuntimeError(f"Ollama HTTP {code}: {raw[:240]}")
        return data

    def respond(self, text: str, spoken: bool = True) -> str:
        self._stop_flag = False
        self.exit_requested = False
        model = selected_model(self.cfg)
        self.last_model = f"local:{model}"

        if not ensure_running(timeout=8.0):
            raise RuntimeError(
                t(
                    "Local AI (Ollama) is not running. Install or start it in Settings → AI & PC → Local AI.",
                    "Paikallinen AI (Ollama) ei ole käynnissä. Asenna tai käynnistä se kohdasta Asetukset → AI & PC → Paikallinen AI.",
                )
            )
        if not has_model(model, installed_models(use_cache=False)):
            raise RuntimeError(
                t(
                    f"Local model '{model}' isn't downloaded yet. Download it in Settings → AI & PC → Local AI.",
                    f"Paikallista mallia '{model}' ei ole vielä ladattu. Lataa se kohdasta Asetukset → AI & PC → Paikallinen AI.",
                )
            )

        if time.time() - self.last_used > 2 * 60 * 60:
            self.messages = []
        self.last_used = time.time()

        tag = "[spoken] " if spoken else "[typed] "
        self.messages.append({"role": "user", "content": tag + text})
        if len(self.messages) > 20:
            self.messages = self.messages[-20:]

        # Orbi-Tools-first: if the request matches an Orbi Tool hint (timer, volume, lights, apps, Orbi control),
        # try the strict JSON tool router first so Local AI reliably runs real Orbi Tools (and real widgets)
        # instead of hallucinating "Timer set!" in plain text. If no tool applies, continue with LocalBrain chat.
        if router_enabled(self.cfg) and _has_local_cmd_hint(text, self.cfg) and not _SKIP_ROUTER_RE.search(text):
            r_status, r_out = route_command_ex(
                text,
                self.cfg,
                ui_action=self.on_ui_action,
                assistant=self.assistant,
                on_step=self.on_step,
                on_step_event=self.on_step_event,
                on_tool=self.on_tool,
                timeout=15.0,
            )
            if r_status == "exit":
                self.exit_requested = True
                return ""
            if r_status == "handled" and r_out:
                self.messages.append({"role": "assistant", "content": r_out})
                return r_out

        tools = _ollama_tools()
        convo: list[dict] = [{"role": "system", "content": self._system_prompt(model)}] + list(self.messages)
        use_tools = True

        for _ in range(self.MAX_TOOL_ROUNDS):
            if self._stop_flag:
                return ""
            on_step = getattr(self, "on_step", None)
            if on_step:
                on_step(t("Thinking locally…", "Ajattelen paikallisesti…"))

            payload: dict = {
                "model": model,
                "stream": False,
                "keep_alive": "10m",
                "messages": convo,
                "options": {"temperature": 0.4},
            }
            if use_tools:
                payload["tools"] = tools

            try:
                data = self._call_ollama(payload)
            except RuntimeError as e:
                if use_tools and "does not support tools" in str(e).lower():
                    use_tools = False
                    payload.pop("tools", None)
                    data = self._call_ollama(payload)
                else:
                    raise

            msg = data.get("message") or {}
            tcalls = msg.get("tool_calls") or []
            reply = str(msg.get("content") or "").strip()

            if not tcalls:
                if reply:
                    self.messages.append({"role": "assistant", "content": reply})
                if getattr(self, "on_step_event", None):
                    self.on_step_event({"type": "done", "name": "", "desc": "Completed", "duration": 0.0})
                return reply or t("Done.", "Valmis.")

            convo.append({"role": "assistant", "content": reply, "tool_calls": tcalls})
            for tc in tcalls:
                if self._stop_flag:
                    return ""
                fn = tc.get("function") or {}
                tname = str(fn.get("name") or "").strip()
                raw_args = fn.get("arguments")
                if isinstance(raw_args, str):
                    try:
                        targs = json.loads(raw_args)
                    except ValueError:
                        targs = {}
                elif isinstance(raw_args, dict):
                    targs = raw_args
                else:
                    targs = {}

                if tname in ("orbi_control", "ui_action"):
                    box = {"exit": False}

                    def _run_orbi(a=targs, b=box):
                        out_txt, is_exit = _execute_orbi_control(
                            a,
                            self.cfg,
                            ui_action=self.on_ui_action,
                            assistant=self.assistant,
                            source_text=text,
                        )
                        b["exit"] = is_exit
                        return out_txt or "Could not perform Orbi action."

                    res = step_text.run_api_tool_step(self, "orbi_control", targs, _run_orbi)
                    if box["exit"]:
                        self.exit_requested = True
                        return ""
                elif tname in skills.TOOLS:
                    clean_args = _coerce_tool_args(targs)
                    res = step_text.run_api_tool_step(
                        self,
                        tname,
                        clean_args,
                        lambda n=tname, a=clean_args: skills.run_tool(n, a),
                    )
                else:
                    res = f"Unknown tool: {tname}"
                convo.append({"role": "tool", "content": str(res)})

        self.messages.append({"role": "assistant", "content": t("Done.", "Valmis.")})
        return t("Done.", "Valmis.")
