"""Live Screen Watch — continuous background object/objective detector for Orbi Windows.

Watches the user's screen on a timer (skipping unchanged frames when smart_skip is enabled),
checks for a target objective + optional reference image using either:
  - Gemini Vision REST API (free or paid Google AI Studio key in Windows Credential Manager)
  - Local Ollama Vision (100% free & unlimited on PC GPU, e.g. gemma3:4b or qwen2.5vl:3b)

When detected with confidence >= min_confidence (and outside cooldown), emits a
`live_watch_alert` event so the Compose Desktop app can show a tiny focus-safe HUD pill
over games without stealing focus.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

import brain_gemini
import core
import keystore
import local_ai

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_OLLAMA_MODEL = "gemma3:4b"

GEMINI_VISION_MODELS: tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3-flash-preview",
)

OLLAMA_VISION_HINTS: tuple[str, ...] = (
    "gemma3",
    "qwen2.5vl",
    "qwen2-vl",
    "qwen3-vl",
    "llama3.2-vision",
    "llava",
    "minicpm-v",
    "moondream",
    "pixtral",
    "bakllava",
)

_SCREEN_MAX_WIDTH = 960
_SCREEN_JPEG_QUALITY = 76
_REF_MAX_DIM = 512
_REF_JPEG_QUALITY = 82
_DIFF_SIZE = (32, 18)
_DIFF_SKIP_THRESHOLD = 2.5


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        v = float(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def _clamp_int(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        v = int(float(val))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def _frame_mad(a: bytes | None, b: bytes | None) -> float:
    """Mean absolute pixel difference (0..255) between two equal-length grayscale byte buffers."""
    if not a or not b or len(a) != len(b):
        return 255.0
    total = 0
    for x, y in zip(a, b):
        total += x - y if x >= y else y - x
    return total / len(a)


def _load_gemini_api_key() -> str:
    try:
        key = (keystore.load("GEMINI_API_KEY") or "").strip()
        if key:
            return key
    except Exception:
        pass
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def _is_vision_ollama_model(name: str) -> bool:
    low = (name or "").strip().lower()
    return any(h in low for h in OLLAMA_VISION_HINTS)


def _list_ollama_models() -> tuple[bool, list[str]]:
    try:
        running, models = local_ai.probe(timeout=0.5, use_cache=False)
        if not running:
            return False, []
        # Sort likely vision models first so the UI highlights the best picks at the top
        ordered = sorted(models, key=lambda m: (0 if _is_vision_ollama_model(m) else 1, m.lower()))
        return True, ordered
    except Exception:
        return False, []


def _encode_pil_image(img: Any, max_dim: int, quality: int) -> bytes:
    if img.mode != "RGB":
        img = img.convert("RGB")
    w, h = img.size
    longest = max(w, h)
    if longest > max_dim and longest > 0:
        scale = max_dim / float(longest)
        img = img.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def grab_screen_frame(monitor: str = "main") -> tuple[str, bytes]:
    """Capture screen and return (jpeg_base64, 32x18_grayscale_bytes)."""
    from PIL import ImageGrab

    all_screens = str(monitor or "main").strip().lower() == "all"
    img = ImageGrab.grab(all_screens=all_screens)
    if img.mode != "RGB":
        img = img.convert("RGB")
    sig = img.convert("L").resize(_DIFF_SIZE).tobytes()
    w, h = img.size
    if w > _SCREEN_MAX_WIDTH and w > 0:
        scale = _SCREEN_MAX_WIDTH / float(w)
        img = img.resize((_SCREEN_MAX_WIDTH, max(1, int(round(h * scale)))))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=_SCREEN_JPEG_QUALITY)
    return base64.b64encode(buf.getvalue()).decode("ascii"), sig


def load_reference_b64(path: str) -> str:
    """Load and resize a reference image from disk into base64 JPEG."""
    p = Path(str(path or "").strip().strip('"'))
    if not p.is_file():
        return ""
    from PIL import Image

    with Image.open(p) as im:
        raw = _encode_pil_image(im, max_dim=_REF_MAX_DIM, quality=_REF_JPEG_QUALITY)
    return base64.b64encode(raw).decode("ascii")


def build_vision_prompt(objective: str, has_reference: bool) -> str:
    target = (objective or "").strip() or "the object shown in the reference image"
    ref_clause = (
        "Image 1 is the REFERENCE target object (ignore background/people around it; focus on the object itself). "
        "Image 2 is the CURRENT LIVE SCREEN. "
        "The object may appear from a different 3D angle, distance, lighting, or partially visible. "
        if has_reference
        else "The image is the CURRENT LIVE SCREEN. "
    )
    return (
        f"{ref_clause}"
        f"Check if this target is visibly present on the live screen right now: {target}\n"
        "Respond ONLY with valid JSON matching this exact schema:\n"
        '{"found": true or false, "confidence": 0 to 100 integer, '
        '"where": "left" | "center" | "right" | "top-left" | "top-right" | "bottom-left" | "bottom-right" | "", '
        '"note": "very short 2-6 word note"}\n'
        "Rules: Be honest and avoid false positives. If not clearly visible, set found=false and confidence<40."
    )


def parse_vision_verdict(raw_text: str) -> dict[str, Any]:
    """Parse model output into normalized {found, confidence, where, note}."""
    txt = (raw_text or "").strip()
    data: dict[str, Any] | None = None
    if txt:
        try:
            parsed = json.loads(txt)
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = local_ai._extract_json_object(txt)

    if not isinstance(data, dict):
        low = txt.lower()
        found_guess = bool(re.search(r'"found"\s*:\s*true', low))
        return {
            "found": found_guess,
            "confidence": 70 if found_guess else 0,
            "where": "",
            "note": txt[:80] if txt else "",
        }

    found_raw = data.get("found", False)
    if isinstance(found_raw, str):
        found = found_raw.strip().lower() in ("true", "yes", "1")
    else:
        found = bool(found_raw)

    conf = _clamp_int(data.get("confidence", 80 if found else 0), 0, 100, 80 if found else 0)
    where = str(data.get("where") or data.get("location") or "").strip().lower()[:32]
    if where in ("none", "n/a", "null", "not found", "unknown"):
        where = ""
    note = str(data.get("note") or data.get("summary") or "").strip()[:100]
    return {
        "found": found,
        "confidence": conf,
        "where": where,
        "note": note,
    }


def query_gemini_vision(
    screen_b64: str,
    objective: str,
    *,
    reference_b64: str = "",
    model: str = DEFAULT_GEMINI_MODEL,
    api_key: str = "",
    timeout: float = 25.0,
) -> dict[str, Any]:
    key = (api_key or _load_gemini_api_key()).strip()
    if not key:
        raise RuntimeError("No Gemini API key saved (add it in Settings -> Keys, or switch to Local Ollama).")

    parts: list[dict[str, Any]] = []
    has_ref = bool(reference_b64)
    if has_ref:
        parts.append({"text": "REFERENCE TARGET OBJECT:"})
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": reference_b64}})
        parts.append({"text": "CURRENT LIVE SCREEN:"})
    parts.append({"inlineData": {"mimeType": "image/jpeg", "data": screen_b64}})
    parts.append({"text": build_vision_prompt(objective, has_reference=has_ref)})

    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 140,
            "responseMimeType": "application/json",
        },
    }
    chosen = (model or DEFAULT_GEMINI_MODEL).strip()
    url = brain_gemini.API.format(model=urllib.parse.quote(chosen, safe=""))
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=brain_gemini._ssl_context()) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:240]
        except Exception:
            pass
        if e.code == 429:
            raise RuntimeError("Gemini rate limit (429) — slowing down checks")
        if e.code in (401, 403):
            raise RuntimeError("Gemini API key rejected (check Settings -> Keys)")
        raise RuntimeError(f"Gemini HTTP {e.code}: {err_body or e.reason}")
    except Exception as e:
        raise RuntimeError(f"Gemini error: {e}")

    text = ""
    cands = payload.get("candidates") or []
    if cands and isinstance(cands[0], dict):
        content = cands[0].get("content") or {}
        for p in content.get("parts") or []:
            if isinstance(p, dict) and p.get("text"):
                text += str(p["text"])
    return parse_vision_verdict(text)


def query_ollama_vision(
    screen_b64: str,
    objective: str,
    *,
    reference_b64: str = "",
    model: str = DEFAULT_OLLAMA_MODEL,
    timeout: float = 35.0,
) -> dict[str, Any]:
    chosen = (model or DEFAULT_OLLAMA_MODEL).strip()
    has_ref = bool(reference_b64)
    images = [reference_b64, screen_b64] if has_ref else [screen_b64]
    body = {
        "model": chosen,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1, "num_predict": 140},
        "messages": [
            {
                "role": "user",
                "content": build_vision_prompt(objective, has_reference=has_ref),
                "images": images,
            }
        ],
    }
    url = f"{local_ai.OLLAMA_HOST}/api/chat"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="replace")[:220]
        except Exception:
            pass
        if e.code == 404:
            raise RuntimeError(f"Ollama model '{chosen}' not installed (run: ollama pull {chosen})")
        raise RuntimeError(f"Ollama HTTP {e.code}: {err_body or e.reason}")
    except urllib.error.URLError:
        raise RuntimeError("Ollama is not running on 127.0.0.1:11434")
    except Exception as e:
        raise RuntimeError(f"Ollama error: {e}")

    msg = payload.get("message") or {}
    text = str(msg.get("content") or payload.get("response") or "")
    return parse_vision_verdict(text)


class LiveScreenWatcher:
    """Thread-safe background Live Screen Watch controller owned by orbi_engine.Engine."""

    def __init__(
        self,
        cfg: dict[str, Any],
        *,
        emit: Callable[[dict[str, Any]], None] | None = None,
        grab_fn: Callable[[str], tuple[str, bytes]] | None = None,
        infer_fn: Callable[[str, str, str, str, str, str], dict[str, Any]] | None = None,
        save_cfg_fn: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.cfg = cfg
        self._emit = emit or (lambda _ev: None)
        self._grab_fn = grab_fn or grab_screen_frame
        self._infer_fn = infer_fn
        self._save_cfg_fn = save_cfg_fn or core.save_config

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._gen = 0

        saved = cfg.get("live_watch") if isinstance(cfg.get("live_watch"), dict) else {}
        self.running = False
        self.objective = str(saved.get("objective") or "").strip()
        self.reference_path = str(saved.get("reference_path") or "").strip()
        self.backend = str(saved.get("backend") or "gemini").strip().lower()
        if self.backend not in ("gemini", "ollama"):
            self.backend = "gemini"
        self.gemini_model = str(saved.get("gemini_model") or cfg.get("gemini_model") or DEFAULT_GEMINI_MODEL).strip()
        self.ollama_model = str(saved.get("ollama_model") or DEFAULT_OLLAMA_MODEL).strip()
        self.interval_sec = _clamp_float(saved.get("interval_sec", 3.0), 1.0, 30.0, 3.0)
        self.cooldown_sec = _clamp_float(saved.get("cooldown_sec", 8.0), 2.0, 60.0, 8.0)
        self.monitor = "all" if str(saved.get("monitor") or "main").strip().lower() == "all" else "main"
        self.min_confidence = _clamp_int(saved.get("min_confidence", 65), 20, 99, 65)
        self.smart_skip = bool(saved.get("smart_skip", True))

        # Cached reference image
        self._ref_cache_key: tuple[str, float] | None = None
        self._ref_cache_b64: str = ""

        # Runtime counters / last result
        self._checks_count = 0
        self._skipped_count = 0
        self._hits_count = 0
        self._last_check_at = ""
        self._last_latency_ms = 0
        self._last_found = False
        self._last_confidence = 0
        self._last_location = ""
        self._last_summary = ""
        self._last_error = ""
        self._last_hit_at = ""
        self._last_hit_mono = 0.0
        self._hit_nonce = 0
        self._prev_sig: bytes | None = None

    def _persist_settings(self) -> None:
        self.cfg["live_watch"] = {
            "objective": self.objective,
            "reference_path": self.reference_path,
            "backend": self.backend,
            "gemini_model": self.gemini_model,
            "ollama_model": self.ollama_model,
            "interval_sec": self.interval_sec,
            "cooldown_sec": self.cooldown_sec,
            "monitor": self.monitor,
            "min_confidence": self.min_confidence,
            "smart_skip": self.smart_skip,
        }
        try:
            self._save_cfg_fn(self.cfg)
        except Exception:
            pass

    def _apply_params_locked(self, params: dict[str, Any] | None, *, persist: bool = True) -> None:
        if not isinstance(params, dict):
            return
        if "objective" in params:
            self.objective = str(params.get("objective") or "").strip()[:300]
        if "referencePath" in params or "reference_path" in params:
            raw_ref = params.get("referencePath", params.get("reference_path", ""))
            new_ref = str(raw_ref or "").strip().strip('"')
            if new_ref != self.reference_path:
                self.reference_path = new_ref
                self._ref_cache_key = None
                self._ref_cache_b64 = ""
        if "backend" in params:
            b = str(params.get("backend") or "gemini").strip().lower()
            if b in ("gemini", "ollama"):
                self.backend = b
        if "geminiModel" in params or "gemini_model" in params:
            gm = str(params.get("geminiModel", params.get("gemini_model", "")) or "").strip()
            if gm:
                self.gemini_model = gm
        if "ollamaModel" in params or "ollama_model" in params:
            om = str(params.get("ollamaModel", params.get("ollama_model", "")) or "").strip()
            if om:
                self.ollama_model = om
        if "intervalSec" in params or "interval_sec" in params:
            self.interval_sec = _clamp_float(
                params.get("intervalSec", params.get("interval_sec", self.interval_sec)),
                1.0,
                30.0,
                self.interval_sec,
            )
        if "cooldownSec" in params or "cooldown_sec" in params:
            self.cooldown_sec = _clamp_float(
                params.get("cooldownSec", params.get("cooldown_sec", self.cooldown_sec)),
                2.0,
                60.0,
                self.cooldown_sec,
            )
        if "monitor" in params:
            self.monitor = "all" if str(params.get("monitor") or "main").strip().lower() == "all" else "main"
        if "minConfidence" in params or "min_confidence" in params:
            self.min_confidence = _clamp_int(
                params.get("minConfidence", params.get("min_confidence", self.min_confidence)),
                20,
                99,
                self.min_confidence,
            )
        if "smartSkip" in params or "smart_skip" in params:
            self.smart_skip = bool(params.get("smartSkip", params.get("smart_skip", self.smart_skip)))
        if persist:
            self._persist_settings()

    def _get_reference_b64(self) -> str:
        with self._lock:
            path = self.reference_path
            cache_key = self._ref_cache_key
            cache_b64 = self._ref_cache_b64
        if not path:
            return ""
        try:
            p = Path(path)
            if not p.is_file():
                return ""
            mtime = p.stat().st_mtime
            if cache_key == (path, mtime) and cache_b64:
                return cache_b64
            b64 = load_reference_b64(path)
            with self._lock:
                self._ref_cache_key = (path, mtime)
                self._ref_cache_b64 = b64
            return b64
        except Exception:
            return ""

    def status(self, *, probe_backends: bool = False) -> dict[str, Any]:
        ollama_running = False
        ollama_models: list[str] = []
        if probe_backends:
            ollama_running, ollama_models = _list_ollama_models()
        gemini_ready = bool(_load_gemini_api_key())
        with self._lock:
            has_ref = bool(self.reference_path and Path(self.reference_path).is_file())
            return {
                "running": self.running,
                "objective": self.objective,
                "referencePath": self.reference_path,
                "hasReference": has_ref,
                "backend": self.backend,
                "geminiModel": self.gemini_model,
                "ollamaModel": self.ollama_model,
                "intervalSec": self.interval_sec,
                "cooldownSec": self.cooldown_sec,
                "monitor": self.monitor,
                "minConfidence": self.min_confidence,
                "smartSkip": self.smart_skip,
                "checksCount": self._checks_count,
                "skippedCount": self._skipped_count,
                "hitsCount": self._hits_count,
                "lastCheckAt": self._last_check_at,
                "lastLatencyMs": self._last_latency_ms,
                "lastFound": self._last_found,
                "lastConfidence": self._last_confidence,
                "lastLocation": self._last_location,
                "lastSummary": self._last_summary,
                "lastError": self._last_error,
                "lastHitAt": self._last_hit_at,
                "lastHitNonce": self._hit_nonce,
                "geminiReady": gemini_ready,
                "ollamaRunning": ollama_running,
                "ollamaModels": ollama_models,
                "geminiModels": list(GEMINI_VISION_MODELS),
            }

    def _emit_status(self, *, probe_backends: bool = False) -> dict[str, Any]:
        st = self.status(probe_backends=probe_backends)
        try:
            self._emit({"type": "live_watch", "watch": st})
        except Exception:
            pass
        return st

    def update(self, params: dict[str, Any] | None) -> dict[str, Any]:
        with self._lock:
            self._apply_params_locked(params, persist=True)
        return self._emit_status(probe_backends=False)

    def start(self, params: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            self._apply_params_locked(params, persist=True)
            has_ref = bool(self.reference_path and Path(self.reference_path).is_file())
            if not self.objective and not has_ref:
                self._last_error = "Set an objective description or choose a reference image first."
                return self._emit_status(probe_backends=True)

            # Reset session counters on fresh start
            self._stop_event.set()
            self._gen += 1
            my_gen = self._gen
            self._stop_event = threading.Event()
            stop_ev = self._stop_event

            self.running = True
            self._checks_count = 0
            self._skipped_count = 0
            self._hits_count = 0
            self._last_found = False
            self._last_confidence = 0
            self._last_location = ""
            self._last_summary = ""
            self._last_error = ""
            self._last_hit_mono = 0.0
            self._prev_sig = None

            t = threading.Thread(
                target=self._watch_loop,
                args=(my_gen, stop_ev),
                daemon=True,
                name="orbi-live-watch",
            )
            self._thread = t
            t.start()

        return self._emit_status(probe_backends=True)

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._gen += 1
            self.running = False
            self._stop_event.set()
            self._thread = None
        return self._emit_status(probe_backends=False)

    def _run_one_check(self, *, allow_skip: bool, force_alert: bool = False) -> dict[str, Any]:
        with self._lock:
            backend = self.backend
            objective = self.objective
            gemini_model = self.gemini_model
            ollama_model = self.ollama_model
            monitor = self.monitor
            min_conf = self.min_confidence
            smart_skip = self.smart_skip
            cooldown = self.cooldown_sec
            prev_sig = self._prev_sig
            checks_so_far = self._checks_count

        ref_b64 = self._get_reference_b64()
        if not objective and not ref_b64:
            with self._lock:
                self._last_error = "Set an objective or reference image first."
            return self._emit_status(probe_backends=False)

        t0 = time.monotonic()
        try:
            screen_b64, sig = self._grab_fn(monitor)
        except Exception as e:
            with self._lock:
                self._last_error = f"Screen capture failed: {e}"
            return self._emit_status(probe_backends=False)

        if allow_skip and smart_skip and checks_so_far > 0 and prev_sig is not None:
            diff = _frame_mad(prev_sig, sig)
            if diff < _DIFF_SKIP_THRESHOLD:
                with self._lock:
                    self._skipped_count += 1
                    self._last_check_at = time.strftime("%H:%M:%S")
                return self._emit_status(probe_backends=False)

        try:
            if self._infer_fn is not None:
                verdict = self._infer_fn(backend, screen_b64, ref_b64, objective, gemini_model, ollama_model)
            elif backend == "ollama":
                verdict = query_ollama_vision(
                    screen_b64,
                    objective,
                    reference_b64=ref_b64,
                    model=ollama_model,
                )
            else:
                verdict = query_gemini_vision(
                    screen_b64,
                    objective,
                    reference_b64=ref_b64,
                    model=gemini_model,
                )
        except Exception as e:
            with self._lock:
                self._last_error = str(e)
                self._last_check_at = time.strftime("%H:%M:%S")
                self._last_latency_ms = int((time.monotonic() - t0) * 1000)
            return self._emit_status(probe_backends=False)

        latency_ms = int((time.monotonic() - t0) * 1000)
        found = bool(verdict.get("found", False))
        conf = _clamp_int(verdict.get("confidence", 0), 0, 100, 0)
        where = str(verdict.get("where") or "").strip()
        note = str(verdict.get("note") or "").strip()
        now_ts = time.strftime("%H:%M:%S")
        now_mono = time.monotonic()

        alert_payload: dict[str, Any] | None = None
        with self._lock:
            self._prev_sig = sig
            self._checks_count += 1
            self._last_check_at = now_ts
            self._last_latency_ms = latency_ms
            self._last_found = found
            self._last_confidence = conf
            self._last_location = where
            self._last_summary = note
            self._last_error = ""

            if found and conf >= min_conf:
                if force_alert or self._last_hit_mono == 0.0 or (now_mono - self._last_hit_mono) >= cooldown:
                    self._last_hit_mono = now_mono
                    self._hits_count += 1
                    self._hit_nonce += 1
                    self._last_hit_at = now_ts
                    label = objective or (Path(self.reference_path).stem if self.reference_path else "Target")
                    alert_payload = {
                        "type": "live_watch_alert",
                        "nonce": self._hit_nonce,
                        "objective": label[:80],
                        "where": where,
                        "note": note,
                        "confidence": conf,
                        "ts": now_ts,
                    }

        st = self._emit_status(probe_backends=False)
        if alert_payload is not None:
            try:
                self._emit(alert_payload)
            except Exception:
                pass
        return st

    def check_once(self, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run a single immediate detection pass (ignores unchanged-frame skip and cooldown)."""
        if params:
            with self._lock:
                self._apply_params_locked(params, persist=True)
        return self._run_one_check(allow_skip=False, force_alert=True)

    def _watch_loop(self, my_gen: int, stop_ev: threading.Event) -> None:
        while not stop_ev.is_set():
            with self._lock:
                if my_gen != self._gen or not self.running:
                    break
                interval = self.interval_sec

            st = self._run_one_check(allow_skip=True, force_alert=False)

            with self._lock:
                if my_gen != self._gen or not self.running:
                    break
                err = str(st.get("lastError") or "")
                wait_sec = interval
                if "429" in err or "rate limit" in err.lower():
                    wait_sec = max(interval * 2.0, 10.0)

            stop_ev.wait(wait_sec)
