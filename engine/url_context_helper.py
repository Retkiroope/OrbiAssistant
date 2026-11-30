"""Safe URL context fetcher for Orbi Run Settings (`url_context`).

When `cfg.get("url_context")` is enabled and a user message contains public HTTP(S) URLs,
fetches readable text from up to 2 URLs (skipping localhost / private / link-local IPs)
so every brain receives clean webpage context alongside the prompt.
"""
from __future__ import annotations

import html
import ipaddress
import re
import socket
import ssl
import urllib.parse
import urllib.request

import lang

_URL_RE = re.compile(r"https?://[^\s<>()\"'\[\]]+", re.I)
_SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript|svg|head)[^>]*>.*?</\1>", re.I | re.S)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t\f\v]+")
_BLANK_RE = re.compile(r"\n{3,}")

MAX_URLS = 2
MAX_BYTES = 262_144
MAX_CHARS_PER_URL = 6_000
TIMEOUT_SECONDS = 6


def extract_urls(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for m in _URL_RE.finditer(text or ""):
        raw = m.group(0).rstrip(".,;:!?'\"")
        if not raw or raw in seen:
            continue
        seen.add(raw)
        found.append(raw)
        if len(found) >= MAX_URLS:
            break
    return found


def is_public_http_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme.lower() not in ("http", "https"):
            return False
        host = (parsed.hostname or "").strip().lower()
        if not host or host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
            return False
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme.lower() == "https" else 80))
        if not infos:
            return False
        for info in infos:
            ip_str = info[4][0].split("%", 1)[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
                or ip_obj.is_unspecified
            ):
                return False
        return True
    except Exception:
        return False


def _html_to_text(raw_html: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub(" ", raw_html)
    cleaned = re.sub(r"</?(p|div|br|li|tr|h[1-6]|section|article|blockquote)[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    lines = [_WS_RE.sub(" ", ln).strip() for ln in cleaned.splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    return _BLANK_RE.sub("\n\n", text).strip()


def fetch_url_text(url: str, timeout: float = TIMEOUT_SECONDS) -> str:
    if not is_public_http_url(url):
        return ""
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OrbiAssistant/2.0",
            "Accept": "text/html,text/plain,text/markdown,application/xhtml+xml,application/json;q=0.9,*/*;q=0.5",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            final_url = resp.geturl() or url
            if final_url != url and not is_public_http_url(final_url):
                return ""
            ctype = str(resp.headers.get("Content-Type", "") or "").lower()
            if any(bin_t in ctype for bin_t in ("image/", "audio/", "video/", "application/octet-stream", "application/pdf", "application/zip")):
                return ""
            raw_bytes = resp.read(MAX_BYTES)
            charset = resp.headers.get_content_charset() or "utf-8"
            decoded = raw_bytes.decode(charset, errors="replace")
            if "html" in ctype or "<html" in decoded[:512].lower() or "<body" in decoded[:512].lower():
                text = _html_to_text(decoded)
            else:
                text = decoded.strip()
            return text[:MAX_CHARS_PER_URL].strip()
    except Exception:
        return ""


def enrich_with_url_context(text: str, cfg: dict | None, on_step=None) -> str:
    if not (cfg or {}).get("url_context", False):
        return text
    urls = extract_urls(text)
    if not urls:
        return text
    blocks: list[str] = []
    for url in urls:
        if callable(on_step):
            try:
                host = urllib.parse.urlparse(url).hostname or url
                on_step(lang.t(f"Reading link ({host})…", f"Luetaan linkkiä ({host})…"))
            except Exception:
                pass
        snippet = fetch_url_text(url)
        if snippet:
            blocks.append(f"--- {url} ---\n{snippet}")
    if not blocks:
        return text
    return text + "\n\n[URL context fetched from link(s) in your message]\n" + "\n\n".join(blocks)
