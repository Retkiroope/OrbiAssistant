"""Live AI Model Search & Custom Model Management for Orbi Windows.

Lets the user search live models directly from official provider APIs (Gemini, OpenRouter,
Claude, and Local Ollama) and permanently add/remove models in Orbi's config (`custom_models`)
so they immediately appear in every Orbi model switcher.

Zero third-party dependencies (pure Python stdlib + Orbi's existing keystore/SSL helpers).
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

import brain_gemini
import core
import keystore
import local_ai

SUPPORTED_MODES = ("gemini", "openrouter", "claude", "claude_pro", "antigravity", "opencode", "local")
SEARCH_PROVIDERS = ("gemini", "openrouter", "claude", "local")

_CACHE_TTL_SEC = 120.0
_cache_lock = threading.Lock()
_raw_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

# Curated Ollama library suggestions (merged with whatever is already installed locally)
OLLAMA_CATALOG: list[tuple[str, str, str]] = [
    ("qwen3:4b", "Qwen 3 4B", "Newer smart & fast local reasoning (~2.5 GB)"),
    ("qwen3:8b", "Qwen 3 8B", "Strong local reasoning & coding (~5.2 GB)"),
    ("gemma4:e2b", "Gemma 4 E2B", "Lightweight Google Gemma 4 multimodal (~2.6 GB)"),
    ("gemma4:e4b", "Gemma 4 E4B", "Newest Google Gemma 4 multimodal (~3.6 GB)"),
    ("gemma3:4b", "Gemma 3 4B", "Fast Google multimodal local model (~3.3 GB)"),
    ("gemma3:12b", "Gemma 3 12B", "High-quality Google local model (~8.1 GB)"),
    ("qwen2.5:3b", "Qwen 2.5 3B", "Balanced & smart everyday local (~1.9 GB)"),
    ("qwen2.5:1.5b", "Qwen 2.5 1.5B", "Fastest & lightest local (~1.0 GB)"),
    ("qwen2.5:7b", "Qwen 2.5 7B", "Smart local chat & tools (~4.7 GB)"),
    ("qwen2.5vl:3b", "Qwen 2.5 VL 3B", "Compact local vision model (~2.5 GB)"),
    ("llama3.2:3b", "Llama 3.2 3B", "Fast Meta everyday chat (~2.0 GB)"),
    ("deepseek-r1:8b", "DeepSeek R1 8B", "Local reasoning model (~4.9 GB)"),
    ("phi4-mini", "Phi-4 Mini", "Compact Microsoft reasoning (~2.5 GB)"),
    ("mistral:7b", "Mistral 7B", "Classic fast 7B local model (~4.1 GB)"),
]


def _load_key(name: str, env_var: str = "") -> str:
    try:
        k = (keystore.load(name) or "").strip()
        if k:
            return k
    except Exception:
        pass
    if env_var:
        return (os.environ.get(env_var) or "").strip()
    return (os.environ.get(name) or "").strip()


def _pretty_label(model_id: str) -> str:
    clean = str(model_id or "").strip().removeprefix("models/")
    tail = clean.split("/")[-1].removesuffix(":free")
    parts = [p for p in tail.replace("_", "-").split("-") if p]
    if not parts:
        return clean
    return " ".join(p.capitalize() if not p[0].isdigit() else p for p in parts[:5])


def _normalize_mode(mode: str) -> str:
    m = str(mode or "").strip().lower()
    if m in SUPPORTED_MODES:
        return m
    return "gemini"


def _normalize_entry(raw: Any) -> dict[str, str] | None:
    if isinstance(raw, str):
        mid = raw.strip().removeprefix("models/")
        if not mid:
            return None
        return {"id": mid, "name": _pretty_label(mid), "desc": "Custom model"}
    if isinstance(raw, dict):
        mid = str(raw.get("id") or "").strip().removeprefix("models/")
        if not mid:
            return None
        name = str(raw.get("name") or "").strip() or _pretty_label(mid)
        desc = str(raw.get("desc") or "").strip() or "Custom model"
        return {"id": mid, "name": name[:80], "desc": desc[:180]}
    return None


def get_custom_models(cfg: dict[str, Any] | None, mode: str | None = None) -> dict[str, list[dict[str, str]]] | list[dict[str, str]]:
    """Return saved custom models from cfg['custom_models'] (all modes or a single mode)."""
    raw_map = (cfg or {}).get("custom_models")
    cleaned: dict[str, list[dict[str, str]]] = {}
    if isinstance(raw_map, dict):
        for k, items in raw_map.items():
            mk = str(k or "").strip().lower()
            if mk not in SUPPORTED_MODES or not isinstance(items, list):
                continue
            seen: set[str] = set()
            out: list[dict[str, str]] = []
            for item in items:
                norm = _normalize_entry(item)
                if norm and norm["id"].lower() not in seen:
                    seen.add(norm["id"].lower())
                    out.append(norm)
            if out:
                cleaned[mk] = out
    if mode is not None:
        return list(cleaned.get(_normalize_mode(mode), []))
    return cleaned


def custom_model_ids(cfg: dict[str, Any] | None, mode: str) -> set[str]:
    entries = get_custom_models(cfg, mode)
    return {e["id"] for e in entries} if isinstance(entries, list) else set()


def add_custom_model(
    cfg: dict[str, Any],
    mode: str,
    model_id: str,
    name: str = "",
    desc: str = "",
    *,
    save_fn: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, str]]:
    mk = _normalize_mode(mode)
    mid = str(model_id or "").strip().removeprefix("models/")
    if not mid:
        raise ValueError("Model ID is required")
    entry = {
        "id": mid,
        "name": (str(name or "").strip() or _pretty_label(mid))[:80],
        "desc": (str(desc or "").strip() or "Added via Model Search")[:180],
    }
    all_custom = get_custom_models(cfg)
    assert isinstance(all_custom, dict)
    cur = list(all_custom.get(mk, []))
    # Replace if already exists, else append
    replaced = False
    for idx, existing in enumerate(cur):
        if existing["id"].lower() == mid.lower():
            cur[idx] = entry
            replaced = True
            break
    if not replaced:
        cur.append(entry)
    all_custom[mk] = cur
    cfg["custom_models"] = all_custom
    try:
        (save_fn or core.save_config)(cfg)
    except Exception:
        pass
    return cur


def remove_custom_model(
    cfg: dict[str, Any],
    mode: str,
    model_id: str,
    *,
    save_fn: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, str]]:
    mk = _normalize_mode(mode)
    mid = str(model_id or "").strip().removeprefix("models/").lower()
    all_custom = get_custom_models(cfg)
    assert isinstance(all_custom, dict)
    cur = [e for e in all_custom.get(mk, []) if e["id"].lower() != mid]
    if cur:
        all_custom[mk] = cur
    else:
        all_custom.pop(mk, None)
    cfg["custom_models"] = all_custom
    try:
        (save_fn or core.save_config)(cfg)
    except Exception:
        pass
    return cur


def merge_with_custom(mode: str, builtin: list[tuple[str, str, str]], cfg: dict[str, Any] | None) -> list[tuple[str, str, str]]:
    """Append user-added custom models for `mode` without duplicating built-in IDs."""
    out = list(builtin)
    existing = {str(item[0]).lower() for item in out if item}
    custom_list = get_custom_models(cfg, mode)
    if isinstance(custom_list, list):
        for entry in custom_list:
            if entry["id"].lower() not in existing:
                out.append((entry["id"], entry["name"], entry["desc"]))
                existing.add(entry["id"].lower())
    return out


# ------------------------------------------------------------ Live Provider Fetchers

def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 15.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    ctx = brain_gemini._ssl_context() if url.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _is_gemini_free_hint(model_id: str) -> bool:
    low = model_id.lower()
    if any(p in low for p in ("carbon", "neon", "argon", "-pro", "robotics")):
        return False
    return any(f in low for f in ("hydrogen", "flash", "gemma"))


def _fetch_gemini_live() -> list[dict[str, Any]]:
    key = _load_key("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("No Gemini API key saved (add your free key in Settings -> AI & PC).")
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
    data = _http_get_json(url, headers={"x-goog-api-key": key})
    out: list[dict[str, Any]] = []
    skip_words = ("embedding", "aqa", "imagen", "veo", "tts", "transcribe", "native-audio", "live", "nano-banana")
    for m in data.get("models") or []:
        if not isinstance(m, dict):
            continue
        methods = m.get("supportedGenerationMethods") or []
        if methods and "generateContent" not in methods:
            continue
        mid = str(m.get("name") or "").removeprefix("models/").strip()
        if not mid:
            continue
        low = mid.lower()
        if any(s in low for s in skip_words):
            continue
        if not (low.startswith("gemini-") or low.startswith("gemma-")):
            continue
        display = str(m.get("displayName") or "").strip() or _pretty_label(mid)
        desc = str(m.get("description") or "").strip()[:160]
        ctx_len = int(m.get("inputTokenLimit") or 0)
        out.append({
            "id": mid,
            "name": display,
            "desc": desc,
            "isFree": _is_gemini_free_hint(mid),
            "contextLength": ctx_len,
            "installed": False,
        })
    # Sort Gemini 4 first, then Gemini 3, then others
    def _sort_key(item: dict[str, Any]) -> tuple[int, int, str]:
        low = item["id"].lower()
        tier = 0 if "gemini-4" in low else (1 if "gemini-3" in low else 2)
        free_rank = 0 if item["isFree"] else 1
        return (tier, free_rank, low)

    out.sort(key=_sort_key)
    return out


def _fetch_openrouter_live() -> list[dict[str, Any]]:
    headers: dict[str, str] = {"HTTP-Referer": "https://orbiassistant.app", "X-Title": "Orbi"}
    key = _load_key("OPENROUTER_API_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = _http_get_json("https://openrouter.ai/api/v1/models", headers=headers, timeout=18.0)
    out: list[dict[str, Any]] = []
    for m in data.get("data") or []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or "").strip()
        if not mid:
            continue
        pricing = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
        try:
            p_in = float(pricing.get("prompt", "1") or "1")
            p_out = float(pricing.get("completion", "1") or "1")
            is_free = (p_in == 0.0 and p_out == 0.0) or mid.endswith(":free") or mid == "openrouter/free"
        except (TypeError, ValueError):
            is_free = mid.endswith(":free") or mid == "openrouter/free"
        name = str(m.get("name") or "").strip() or _pretty_label(mid)
        desc = str(m.get("description") or "").strip().replace("\n", " ")[:160]
        ctx_len = int(m.get("context_length") or 0)
        out.append({
            "id": mid,
            "name": name,
            "desc": desc,
            "isFree": is_free,
            "contextLength": ctx_len,
            "installed": False,
        })
    out.sort(key=lambda x: (0 if x["isFree"] else 1, -x["contextLength"], x["id"].lower()))
    return out


def _fetch_claude_live() -> list[dict[str, Any]]:
    key = _load_key("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("No Claude API key saved (add your key in Settings -> AI & PC).")
    data = _http_get_json(
        "https://api.anthropic.com/v1/models?limit=100",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        timeout=15.0,
    )
    out: list[dict[str, Any]] = []
    for m in data.get("data") or []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or "").strip()
        if not mid:
            continue
        name = str(m.get("display_name") or "").strip() or _pretty_label(mid)
        created = str(m.get("created_at") or "")[:10]
        desc = f"Anthropic API model ({created})" if created else "Anthropic API model"
        out.append({
            "id": mid,
            "name": name,
            "desc": desc,
            "isFree": False,
            "contextLength": 0,
            "installed": False,
        })
    return out


def _fetch_ollama_live() -> list[dict[str, Any]]:
    running, installed = local_ai.probe(timeout=0.7, use_cache=False)
    installed_low = {m.lower() for m in installed}
    seen: set[str] = set()
    out: list[dict[str, Any]] = []

    for m in installed:
        low = m.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append({
            "id": m,
            "name": local_ai.model_display_name(m),
            "desc": "Installed on this PC (100% free & offline)",
            "isFree": True,
            "contextLength": 0,
            "installed": True,
        })

    for mid, name, desc in OLLAMA_CATALOG:
        if mid.lower() in seen or f"{mid.lower()}:latest" in seen:
            continue
        seen.add(mid.lower())
        is_inst = mid.lower() in installed_low or f"{mid.lower()}:latest" in installed_low
        out.append({
            "id": mid,
            "name": name,
            "desc": desc + (" · Installed" if is_inst else (" · Pull via Local AI" if running else " · Needs Ollama")),
            "isFree": True,
            "contextLength": 0,
            "installed": is_inst,
        })
    return out


def _builtin_ids_for(mode: str, cfg: dict[str, Any] | None) -> set[str]:
    try:
        if mode == "gemini":
            return {m[0].lower() for m in brain_gemini.MODELS}
        if mode == "openrouter":
            import brain_openrouter
            return {m[0].lower() for m in brain_openrouter.MODELS}
        if mode == "claude":
            import usage
            return {m[0].lower() for m in usage.MODELS}
        if mode == "local":
            return {m[0].lower() for m in local_ai.MODELS}
    except Exception:
        pass
    return set()


def search_models(
    provider: str,
    query: str = "",
    *,
    free_only: bool = False,
    refresh: bool = False,
    limit: int = 60,
    cfg: dict[str, Any] | None = None,
    fetch_fn: Callable[[str], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Search live models for a provider (`gemini`, `openrouter`, `claude`, `local`)."""
    prov = str(provider or "gemini").strip().lower()
    if prov not in SEARCH_PROVIDERS:
        prov = "gemini"

    now = time.monotonic()
    items: list[dict[str, Any]] | None = None
    if not refresh and fetch_fn is None:
        with _cache_lock:
            cached = _raw_cache.get(prov)
            if cached and (now - cached[0]) < _CACHE_TTL_SEC:
                items = list(cached[1])

    if items is None:
        try:
            if fetch_fn is not None:
                items = list(fetch_fn(prov))
            elif prov == "gemini":
                items = _fetch_gemini_live()
            elif prov == "openrouter":
                items = _fetch_openrouter_live()
            elif prov == "claude":
                items = _fetch_claude_live()
            else:
                items = _fetch_ollama_live()
            if fetch_fn is None:
                with _cache_lock:
                    _raw_cache[prov] = (now, list(items))
        except urllib.error.HTTPError as e:
            return {
                "ok": False,
                "provider": prov,
                "models": [],
                "total": 0,
                "error": f"{prov.capitalize()} API HTTP {e.code} ({e.reason})",
            }
        except Exception as e:
            return {
                "ok": False,
                "provider": prov,
                "models": [],
                "total": 0,
                "error": str(e),
            }

    q = str(query or "").strip().lower()
    tokens = [tok for tok in q.split() if tok]
    builtin_ids = _builtin_ids_for(prov, cfg)
    custom_ids = {cid.lower() for cid in custom_model_ids(cfg, prov)}

    filtered: list[dict[str, Any]] = []
    for raw in items:
        if free_only and not raw.get("isFree", False):
            continue
        mid = str(raw.get("id") or "")
        name = str(raw.get("name") or "")
        desc = str(raw.get("desc") or "")
        hay = f"{mid} {name} {desc}".lower()
        if tokens and not all(tok in hay for tok in tokens):
            continue
        low_id = mid.lower()
        is_custom = low_id in custom_ids
        is_builtin = low_id in builtin_ids
        filtered.append({
            **raw,
            "alreadyInOrbi": is_builtin or is_custom,
            "isCustom": is_custom,
        })

    cap = max(1, min(int(limit or 60), 150))
    return {
        "ok": True,
        "provider": prov,
        "total": len(filtered),
        "models": filtered[:cap],
        "error": "",
    }
