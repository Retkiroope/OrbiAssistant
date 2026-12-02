"""Gemini brain (Google AI Studio's free API key) with the same PC tools as the other brains,
plus file tools for the user's projects (file_tools.py: project folders only, claim_app first, logged).

Picked by hand in the AI menu (never switched to by itself). Uses Google's REST API directly
(no extra Python package). The key is kept in Windows Credential Manager ("Jarvis/GEMINI_API_KEY"),
like the Claude API key. Free tier: no Google Search grounding, so web questions open a Google search
in the browser instead. No shell: it can't run programs or tests, so its project changes are UNTESTED.
"""
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

import file_tools
import lang
import locks
import skills
from brain_smart import IDLE_RESET_SECONDS, build_system, tag

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-4-hydrogen"     # newest + best free/paid default model (aistudio.google.com/docs/models, Dec 2026)
# Gemini API models (Google AI Studio key). id, name, description
MODELS = [("gemini-4-hydrogen", "Gemini 4 Hydrogen API", "Newest default Gemini 4. Fast, accurate, free tier + paid."),
          ("gemini-3.8-flash", "Gemini 3.8 Flash API", "Fast Flash model. Free tier (or paid token pricing)."),
          ("gemini-3.5-flash-lite", "Gemini 3.5 Flash Lite API", "Lightest and fastest, highest free daily limit."),
          ("gemini-3.6-flash", "Gemini 3.6 Flash API", "Previous Flash model. Free tier, its own daily limit."),
          ("gemini-3-flash-preview", "Gemini 3 Flash API", "Gemini 3 Flash (preview). Free tier, its own daily limit."),
          ("gemini-3.1-flash-lite", "Gemini 3.1 Flash Lite API", "Older Flash Lite. Free tier, its own daily limit."),
          ("gemini-4-neon", "Gemini 4 Neon API", "Frontier Gemini 4 for complex coding & reasoning (paid tier)."),
          ("gemini-4-carbon", "Gemini 4 Carbon API", "Strongest flagship Gemini 4 for hardest tasks (paid tier)."),
          ("gemini-4-argon", "Gemini 4 Argon API", "Efficient Gemini 4 frontier reasoning model (paid tier).")]
TIMEOUT = 90
MAX_ROUNDS = 10


class GeminiError(RuntimeError):
    pass


def _ssl_context():
    """Return an SSLContext backed by certifi or macOS /etc/ssl/cert.pem (fixes uv standalone Python on Mac)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    if os.path.isfile("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def _clean_schema(schema):
    """Orbi's tool schemas -> Gemini's OpenAPI subset (no additionalProperties)."""
    if isinstance(schema, dict):
        return {k: _clean_schema(v) for k, v in schema.items() if k != "additionalProperties"}
    if isinstance(schema, list):
        return [_clean_schema(v) for v in schema]
    return schema


def _project_tools() -> dict:
    from brain_claude_pro import CLAIM_DESC, CLAIM_SCHEMA
    tools = {n: (None, d, sch) for n, (d, sch) in file_tools.SCHEMAS.items()}
    tools["claim_app"] = (None, CLAIM_DESC, CLAIM_SCHEMA)
    return tools


def project_prompt(cfg: dict, folders: list) -> str:
    """Claude Pro's project rules, with Gemini's tool names and log name."""
    import edition
    if edition.SIMPLE:          # Free / Plus: Documents only, no projects
        return edition.rules(dict(cfg, shell_access=False))     # Gemini API has no shell of its own
    from brain_claude_pro import PROJECT_PROMPT, SHELL_LINE
    held = [f"  - in {f}: " + locks.describe(l) + "\n" for f in folders for l in locks.active(f)
            if not locks.mine(l)]
    text = PROJECT_PROMPT.format(now=time.strftime("%Y-%m-%d %H:%M"),
                                 folders="\n".join(f"  - {f}" for f in folders) or "  (none yet)",
                                 locked=("- LOCKED RIGHT NOW (don't change these apps):\n" + "".join(held)) if held else "")
    return (text.replace(SHELL_LINE,
                         "- You have list_files, read_file, search_files, edit_file and write_file (project folders only).\n"
                         "  There is no shell: you can't run programs or tests and you can't delete files. If something needs\n"
                         "  that, say so and suggest Claude Pro or Antigravity (they have a shell).")
            .replace("(Glob for its folder / main files;", "(list_files for its folder / main files;")
            .replace("If it isn't there, call ask_project_folder: Orbi asks the user to pick its folder\n"
                     "  and you continue with it.",
                     "If it isn't there, tell the user to add its folder in Orbi's Settings > Project folders.")
            .replace("Claude (via Orbi)", "Gemini (via Orbi)")
            .replace("Edit/Write", "edit_file/write_file"))


def tool_declarations() -> list:
    decls = []
    for name, (_, desc, schema) in {**skills.TOOLS, **_project_tools()}.items():
        d = {"name": name, "description": desc}
        if schema.get("properties"):
            d["parameters"] = _clean_schema(schema)
        decls.append(d)
    return [{"functionDeclarations": decls}]


def result_parts(name: str, result) -> list:
    """skills.run_tool result -> Gemini parts: a functionResponse (+ the screenshot as an image)."""
    if not isinstance(result, list):
        return [{"functionResponse": {"name": name, "response": {"result": str(result)}}}]
    text = " ".join(str(b.get("text", "")) for b in result if b.get("type") == "text") or "done"
    parts = [{"functionResponse": {"name": name, "response": {"result": text}}}]
    for b in result:
        if b.get("type") == "image":
            src = b["source"]
            parts.append({"inlineData": {"mimeType": src["media_type"], "data": src["data"]}})
    return parts


SAFETY_CATEGORIES = (
    "HARM_CATEGORY_HARASSMENT",
    "HARM_CATEGORY_HATE_SPEECH",
    "HARM_CATEGORY_SEXUALLY_EXPLICIT",
    "HARM_CATEGORY_DANGEROUS_CONTENT",
)
MEDIA_RES_MAP = {
    "low": "MEDIA_RESOLUTION_LOW",
    "medium": "MEDIA_RESOLUTION_MEDIUM",
    "high": "MEDIA_RESOLUTION_HIGH",
}


def build_gemini_request_body(cfg: dict | None, system: str, contents: list, minimal: bool = False) -> dict:
    """Construct Gemini generateContent payload with Run Settings (grounding, URL context, safety, media res, max tokens)."""
    c = cfg or {}
    tools = tool_declarations()
    gen_cfg: dict = {}
    try:
        max_tok = int(c.get("max_output_tokens") or 0)
    except (TypeError, ValueError):
        max_tok = 0
    if max_tok > 0:
        gen_cfg["maxOutputTokens"] = min(65536, max(512, max_tok))

    body: dict = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "tools": tools,
    }
    if minimal:
        if gen_cfg:
            body["generationConfig"] = gen_cfg
        return body

    if bool(c.get("google_search_grounding", False)):
        tools = tools + [{"googleSearch": {}}]
    if bool(c.get("url_context", False)):
        tools = tools + [{"urlContext": {}}]
    body["tools"] = tools

    res_enum = MEDIA_RES_MAP.get(str(c.get("media_resolution", "default") or "default").strip().lower())
    if res_enum:
        gen_cfg["mediaResolution"] = res_enum
    if gen_cfg:
        body["generationConfig"] = gen_cfg

    safety_lvl = str(c.get("safety_level", "default") or "default").strip().lower()
    threshold = {"only_high": "BLOCK_ONLY_HIGH", "off": "BLOCK_NONE"}.get(safety_lvl)
    if threshold:
        body["safetySettings"] = [{"category": cat, "threshold": threshold} for cat in SAFETY_CATEGORIES]
    return body


def _text_of(content: dict) -> str:
    return "\n".join(p["text"].strip() for p in content.get("parts", [])
                     if isinstance(p.get("text"), str) and p["text"].strip() and not p.get("thought"))


class GeminiBrain:
    provider = "gemini"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        import core
        self.key = core.api_key("gemini")
        self.messages: list = []        # plain {"role", "content"} turns (shared with reopened chats)
        self.contents: list = []        # Gemini's own history (keeps tool calls + thought signatures)
        self.last_used = time.time()
        self.on_tool = None
        self.on_step = None
        self.on_step_event = None
        self.on_usage = None
        self.on_text = None
        self.last_model = None

    @property
    def model(self) -> str:
        m = self.cfg.get("gemini_model")
        allowed = {x[0] for x in MODELS}
        try:
            import model_catalog
            allowed |= model_catalog.custom_model_ids(self.cfg, "gemini")
        except Exception:
            pass
        return m if m in allowed else DEFAULT_MODEL     # an old saved model -> the default

    def reset(self) -> None:
        self.messages, self.contents = [], []

    def _seed(self) -> None:
        """A reopened old chat (plain messages) becomes Gemini history once."""
        if self.contents or not self.messages:
            return
        for m in self.messages:
            content = m.get("content")
            if not isinstance(content, str):
                content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
            if content:
                self.contents.append({"role": "model" if m.get("role") == "assistant" else "user",
                                      "parts": [{"text": content}]})

    def _post(self, body: dict) -> dict:
        req = urllib.request.Request(API.format(model=self.model), data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": (self.key or "").strip()},
                                     method="POST")
        import usage
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=_ssl_context()) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            if e.code == 429:
                try:
                    usage.record_gemini(self.model, limited=True)
                except Exception:
                    pass
                raise GeminiError(f"Gemini 429 quota: the free limit for {self.model} is used up for now "
                                  f"({msg or 'rate limit'})") from None
            raise GeminiError(f"Gemini {e.code}: {msg or e.reason}") from None
        try:
            usage.record_gemini(data.get("modelVersion") or self.model, data.get("usageMetadata"))
            if self.on_usage:
                self.on_usage()
        except Exception as e:
            print(f"  (usage tracking failed: {e})")
        return data

    def respond(self, text: str, spoken: bool = True) -> str:
        if time.time() - self.last_used > IDLE_RESET_SECONDS:
            self.reset()
        self.last_used = time.time()
        self._seed()
        start = len(self.contents)
        self.contents.append({"role": "user", "parts": [{"text": tag(text, spoken)}]})
        from brain_claude_pro import project_folders
        folders = project_folders(self.cfg)
        self.files = file_tools.Files(folders, self.cfg.get("file_tools_skip"))
        web_on = bool(self.cfg.get("google_search_grounding", False))
        system = build_system(self.cfg, self.model, web_search=web_on, vision=True) + project_prompt(self.cfg, folders)
        reply = ""
        minimal_fallback = False
        try:
            reply = ""
            import steps as step_text
            for round_i in range(MAX_ROUNDS):
                if round_i > 0 and getattr(self, "on_step", None):
                    self.on_step(lang.t("Thinking…", "Ajattelen…"))
                req_body = build_gemini_request_body(self.cfg, system, self.contents, minimal=minimal_fallback)
                try:
                    data = self._post(req_body)
                except GeminiError as ge:
                    # Some free/older Gemini models reject combining functionDeclarations + googleSearch/urlContext
                    # or BLOCK_NONE / mediaResolution; fall back automatically so the turn still succeeds.
                    if not minimal_fallback and str(ge).startswith("Gemini 400:"):
                        minimal_fallback = True
                        data = self._post(build_gemini_request_body(self.cfg, system, self.contents, minimal=True))
                    else:
                        raise
                self.last_model = data.get("modelVersion") or self.model
                cands = data.get("candidates") or []
                if not cands:
                    why = (data.get("promptFeedback") or {}).get("blockReason", "no answer")
                    raise GeminiError(f"Gemini gave no answer ({why})")
                content = cands[0].get("content") or {"role": "model", "parts": []}
                content.setdefault("role", "model")
                self.contents.append(content)       # as-is: keeps thought signatures for the next round
                calls = [p["functionCall"] for p in content.get("parts", []) if p.get("functionCall")]
                if not calls:
                    reply = _text_of(content)
                    break
                parts = []
                for call in calls:
                    name, args = call.get("name", ""), call.get("args") or {}
                    print(f"  [gemini doing] {name} {args}")
                    res = step_text.run_api_tool_step(self, name, args, lambda: self._run_tool(name, args))
                    parts += result_parts(name, res)
                self.contents.append({"role": "user", "parts": parts})
            self.messages += [{"role": "user", "content": tag(text, spoken)},
                              {"role": "assistant", "content": reply}]
            return reply or lang.t("(no text in the answer)", "(vastauksessa ei tekstiä)")
        except Exception:
            del self.contents[start:]           # keep the history valid after a failed request
            raise
        finally:
            self._after_answer(folders, text, reply)

    def _run_tool(self, name: str, args: dict):
        if name == "claim_app":
            return self._claim(**args)
        if name in file_tools.SCHEMAS:
            try:
                return getattr(self.files, name)(**args)
            except (TypeError, ValueError, OSError) as e:
                return f"Error: {e}"
        return skills.run_tool(name, args)

    def _claim(self, project_folder: str = "", app: str = ".", task: str = "", force: bool = False) -> str:
        from pathlib import Path
        from brain_claude_pro import _claim_app
        result = _claim_app(self, project_folder, app, task, force)
        if result.startswith("OK"):
            root = self.files.root_of(Path(project_folder).resolve())
            if root is not None:
                self.files.claimed.append((root, "." if app.strip() in ("", "/") else app))
        return result

    def _after_answer(self, folders, text, reply) -> None:
        """Like Claude Pro: release this answer's app locks, and log changed files if the AI didn't."""
        changed = list(getattr(getattr(self, "files", None), "changed", []) or [])
        if changed:
            try:
                from pathlib import Path
                from brain_claude_pro import log_missing_handoff
                log_missing_handoff([Path(f) for f in folders], changed, text, reply)
            except Exception as e:
                print(f"  (HANDOFF auto-log failed: {e})")
        for f in folders:
            try:
                locks.release(f)
            except Exception as e:
                print(f"  (couldn't release lock in {f}: {e})")


def check(key: str, model: str = DEFAULT_MODEL) -> tuple:
    """Free check (no tokens): does the key see the model? Returns (ok, text)."""
    clean_key = (key or "").strip()
    clean_model = (model if isinstance(model, str) else "").strip() or DEFAULT_MODEL
    if clean_model.startswith("models/"):
        clean_model = clean_model[len("models/"):]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(clean_model, safe='')}"
    req = urllib.request.Request(url, headers={"x-goog-api-key": clean_key})
    try:
        with urllib.request.urlopen(req, timeout=20, context=_ssl_context()):
            return True, lang.t("Gemini: key OK", "Gemini: avain OK")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False, lang.t(f"Gemini: key OK, but model {clean_model} isn't available",
                                 f"Gemini: avain OK, mutta mallia {clean_model} ei ole saatavilla")
        if e.code == 429:
            return True, lang.t("Gemini: key OK (rate-limited right now)",
                                "Gemini: avain OK (rajoitettu juuri nyt)")
        return False, lang.t("Gemini's API key was rejected", "Gemini-avain hylättiin")
    except Exception as e:
        print(f"  [gemini check] {type(e).__name__}: {e}")
        return False, lang.t("Gemini can't be reached", "Gemini-palveluun ei saada yhteyttä")
