"""Short live status lines for what Claude Pro / Antigravity are doing right now ("Reading app.py",
"Running: python -m unittest", "Searching the web: ..."). Shown in Orbi's status line while it works
(user, 24 Nov: "show the real step"). Built from the events the CLIs already send: costs no time or tokens.
"""
from pathlib import PurePath

from lang import t

KINDS = {
    "read": ("Reading {}", "Luen {}"),
    "edit": ("Editing {}", "Muokkaan {}"),
    "write": ("Writing {}", "Kirjoitan {}"),
    "search": ("Searching files {}", "Etsin tiedostoista {}"),
    "list": ("Looking in {}", "Katson kansiota {}"),
    "run": ("Running: {}", "Ajan: {}"),
    "web": ("Searching the web: {}", "Haen netistä: {}"),
    "page": ("Reading web page {}", "Luen verkkosivua {}"),
}

# tool name -> kind (Claude Code names, Antigravity names, OpenCode lowercase names, API file_tools)
TOOL_KIND = {"Read": "read", "Edit": "edit", "MultiEdit": "edit", "Write": "write", "Glob": "search", "Grep": "search",
             "Bash": "run", "PowerShell": "run", "WebSearch": "web", "WebFetch": "page", "NotebookEdit": "edit",
             "view_file": "read", "read_file": "read", "read": "read",
             "replace_file_content": "edit", "multi_replace_file_content": "edit", "edit_file": "edit", "edit": "edit",
             "sed_file": "edit", "notebook_edit": "edit",
             "write_to_file": "write", "write_file": "write", "write": "write", "create_file": "write",
             "grep_search": "search", "find_by_name": "search", "glob": "search", "grep": "search",
             "search_files": "search",
             "list_dir": "list", "list_files": "list",
             "run_command": "run", "bash": "run", "shell": "run",
             "search_web": "web", "read_url_content": "page", "open_browser_url": "page", "read_browser_page": "page"}

MCP_FRIENDLY = {
    "open_app": ("Opening {val}", "Avaan: {val}", ("name", "app")),
    "add_app": ("Adding custom app: {val}", "Lisään ohjelman: {val}", ("name",)),
    "remove_app": ("Removing custom app: {val}", "Poistan ohjelman: {val}", ("name",)),
    "close_app": ("Closing {val}", "Suljen: {val}", ("name", "app")),
    "open_url": ("Opening website: {val}", "Avaan sivuston: {val}", ("url", "name")),
    "open_website": ("Opening website: {val}", "Avaan sivuston: {val}", ("url", "name")),
    "look_at_screen": ("Looking at the screen", "Katson näyttöä", ()),
    "claim_app": ("Locking project: {val}", "Lukitsen projektin: {val}", ("app", "project_folder", "task")),
    "ask_project_folder": ("Asking for folder: {val}", "Kysyn kansiota: {val}", ("project", "path")),
    "request_folder_access": ("Asking to use folder: {val}", "Kysyn lupaa kansioon: {val}", ("path",)),
    "remember": ("Saving note: {val}", "Tallennan muistiinpanon: {val}", ("note", "text", "fact")),
    "forget": ("Removing note: {val}", "Poistan muistiinpanon: {val}", ("query", "note", "text")),
    "web_search": ("Searching the web: {val}", "Haen netistä: {val}", ("query", "q")),
    "web_search_in_browser": ("Opening Google search: {val}", "Avaan Google-haun: {val}", ("query", "q")),
    "set_volume": ("Setting volume to {val}%", "Asetan äänenvoimakkuudeksi {val}%", ("level", "volume")),
    "media": ("Media control: {val}", "Mediaohjaus: {val}", ("action", "cmd")),
    "set_timer": ("Setting timer: {val}", "Asetan ajastimen: {val}", ("label", "seconds", "minutes")),
    "get_timers": ("Checking active timers", "Tarkistan ajastimet", ()),
    "cancel_timers": ("Cancelling timer: {val}", "Peruutan ajastimen: {val}", ("label",)),
    "add_timer_checkpoint": ("Setting timer checkpoint", "Asetan ajastimen väli-ilmoituksen", ("seconds_left", "label")),
    "schedule_action": ("Scheduling action: {val}", "Ajastan toiminnon: {val}", ("action_text",)),
    "clipboard": ("Clipboard: {val}", "Leikepöytä: {val}", ("action",)),
    "show_desktop": ("Showing desktop", "Näytetään työpöytä", ()),
    "empty_recycle_bin": ("Emptying Recycle Bin", "Tyhjennetään roskakori", ()),
    "run_ahk": ("Running AHK script: {val}", "Ajan AHK-skriptiä: {val}", ("name", "script")),
    "power": ("Power action: {val}", "Virtatoiminto: {val}", ("action",)),
    "ikea_lights": ("Controlling IKEA lights ({val})", "Ohjaan IKEA-valoja ({val})", ("target", "action")),
    "orbi_control": ("Controlling Orbi: {val}", "Ohjaan Orbia: {val}", ("action", "value")),
    "ui_action": ("Controlling Orbi: {val}", "Ohjaan Orbia: {val}", ("action",)),
}

PATH_KEYS = ("file_path", "filePath", "FilePath", "path", "Path", "AbsolutePath", "TargetFile", "target_file",
             "TargetPath", "target_path", "AbsoluteUri", "FileUri", "file_uri", "fileUri", "uri", "Uri",
             "folder", "project_folder", "DirectoryPath", "directory_path", "dir", "directory",
             "SearchPath", "SearchDirectory", "notebook_path", "File", "file", "filename", "file_name", "fileName")
PATH_KEYS_LOW = tuple(k.lower() for k in PATH_KEYS)
CMD_KEYS = ("command", "CommandLine", "Command")
QUERY_KEYS = ("pattern", "query", "text", "Query", "Pattern", "SearchQuery")
URL_KEYS = ("url", "Url", "URL")


def _first(args: dict, keys) -> str:
    for k in keys:
        v = args.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _first_ci(args: dict, keys_low) -> object:
    low_map = {str(k).lower(): v for k, v in args.items()}
    for k in keys_low:
        v = low_map.get(k)
        if v is not None and v != "":
            return v
    return None


def _clean_path_str(raw: str) -> str:
    s = raw.strip()
    if s.lower().startswith("file://"):
        from urllib.parse import unquote
        s = unquote(s[7:])
        if len(s) >= 3 and s[0] == "/" and s[2] == ":":
            s = s[1:]
    return s


def _extract_path(args: dict) -> str:
    """Find a file/folder path or URI in tool args (case-insensitive, handles camelCase/PascalCase/nested dicts)."""
    if not isinstance(args, dict) or not args:
        return ""
    low_map = {str(k).lower(): v for k, v in args.items()}
    for k in PATH_KEYS_LOW:
        v = low_map.get(k)
        if isinstance(v, str) and v.strip() and "\n" not in v and len(v) < 500:
            return _clean_path_str(v)
    # Fallback: any key containing path/file/dir/folder/uri
    for k, v in args.items():
        kl = str(k).lower()
        if isinstance(v, str) and v.strip() and "\n" not in v and len(v) < 500:
            if any(tok in kl for tok in ("path", "file", "dir", "folder", "uri")):
                return _clean_path_str(v)
    # Fallback: any short single-line string value that looks like a filesystem path or file:// URI
    for v in args.values():
        if isinstance(v, str) and v.strip() and "\n" not in v and len(v) < 500:
            sv = v.strip()
            if sv.lower().startswith("file://") or ":\\" in sv or ":/" in sv or sv.startswith("/"):
                return _clean_path_str(sv)
    # Fallback: 1-level nested dict (e.g. {"target": {"path": "..."}})
    for v in args.values():
        if isinstance(v, dict):
            sub = _extract_path(v)
            if sub:
                return sub
    return ""


def extract_cmd(tool: str, args: dict | None = None) -> str:
    """Return a short command line ONLY for genuine shell tools (never bare tool names like read_file or call_mcp_tool)."""
    tool = (tool or "").strip()
    args = args if isinstance(args, dict) else {}
    if tool == "call_mcp_tool" or tool.startswith("mcp__"):
        inner, iargs = _unpack_mcp(tool, args)
        if inner:
            tool, args = inner, iargs
    if tool == "orbi_run_command":
        tool = "run_command"
    if TOOL_KIND.get(tool) != "run":
        return ""
    cmd = _first(args, CMD_KEYS)
    return cmd.splitlines()[0].strip()[:120] if cmd else ""


def _short(text: str, n: int = 100) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1] + "…"


def _basename(path: str) -> str:
    cleaned = _clean_path_str(path).replace("\\", "/").rstrip("/")
    if not cleaned:
        return ""
    return PurePath(cleaned).name or cleaned


def _friendly_command(cmd: str) -> tuple[str, str]:
    """Translates raw shell commands into plain human language + tech hint."""
    import re
    raw = cmd.strip()
    c_low = raw.lower()

    # Extract target file / directory name if present (handles -Path "C:\...", 'C:/...', etc.)
    p_match = re.search(r'[\'"]?([a-zA-Z]:[^\r\n\'"]+|\b[a-zA-Z0-9_\-\.\\]+\.[a-zA-Z0-9]+)[\'"]?', raw)
    file_name = PurePath(p_match.group(1).replace("\\", "/")).name if p_match else ""

    if any(k in c_low for k in ("get-content", "cat ", "type ")):
        tgt = file_name or "file"
        return f"Reading file: {tgt}", f"Luen tiedostoa: {tgt}"
    if any(k in c_low for k in ("set-content", "out-file", "add-content")):
        tgt = file_name or "file"
        return f"Writing file: {tgt}", f"Kirjoitan tiedostoon: {tgt}"
    if any(k in c_low for k in ("select-string", "grep ", "findstr")):
        return f"Searching in files ({file_name or 'code'})", f"Etsin koodista ({file_name or 'tiedostot'})"
    if any(k in c_low for k in ("get-childitem", "dir ", "ls ")):
        return "Listing files in directory", "Listaan kansion tiedostoja"
    if "unittest" in c_low or "pytest" in c_low or "run_tests" in c_low:
        return "Running automated tests", "Ajan testejä"
    if c_low.startswith("python "):
        return f"Running Python ({file_name or 'script'})", f"Ajan Python-skriptiä ({file_name or 'skripti'})"
    if c_low.startswith("git "):
        return "Checking git status & diff", "Tarkistan git-tilannetta"
    if c_low.startswith("npm "):
        return "Running npm command", "Ajan npm-komentoa"

    short_cmd = _short(raw, 70)
    return f"Running: {short_cmd}", f"Ajan: {short_cmd}"


def _format_mcp_friendly(inner: str, iargs: dict) -> str:
    en_tpl, fi_tpl, val_keys = MCP_FRIENDLY[inner]
    val = ""
    if inner == "claim_app":
        app = str(iargs.get("app") or "").strip().strip("/\\")
        pf = str(iargs.get("project_folder") or "").strip()
        if app and app != ".":
            val = _short(_basename(app), 50)
        elif pf:
            val = _short(_basename(pf), 50)
        else:
            task = str(iargs.get("task") or "").strip()
            if task:
                val = _short(task, 50)
    else:
        for k in val_keys:
            v = iargs.get(k)
            if v is not None and str(v).strip():
                raw = str(v).strip()
                val = _short(_basename(raw) if ("\\" in raw or "/" in raw) and k in PATH_KEYS else raw, 50)
                break
    if "{val}" in en_tpl:
        if val:
            return t(en_tpl.format(val=val), fi_tpl.format(val=val))
        return t(en_tpl.replace(" ({val})", "").replace(": {val}", "").replace(" {val}", ""),
                 fi_tpl.replace(" ({val})", "").replace(": {val}", "").replace(" {val}", ""))
    return t(en_tpl, fi_tpl)


def describe(tool: str, args: dict | None = None) -> str | None:
    """One status line for a tool call, or None when it isn't one of the CLIs' own tools."""
    kind = TOOL_KIND.get(tool)
    if not kind:
        return None
    args = args if isinstance(args, dict) else {}
    if kind == "run":
        cmd = _first(args, CMD_KEYS) or ""
        if not cmd:
            return t("Running command", "Ajan komentoa")
        en_desc, fi_desc = _friendly_command(cmd)
        if not en_desc.startswith("Running:"):
            cmd_short = _short(cmd.splitlines()[0], 60)
            en_desc = f"{en_desc}  ({cmd_short})"
            fi_desc = f"{fi_desc}  ({cmd_short})"
        return t(en_desc, fi_desc)
    elif kind == "web":
        target = _short(_first(args, QUERY_KEYS), 50)
    elif kind == "page":
        url = _first(args, URL_KEYS)
        target = url.split("//", 1)[-1].split("/", 1)[0] if url else ""
    elif kind == "search":
        q = _first(args, QUERY_KEYS)
        target = f"({_short(q, 40)})" if q else ""
    elif kind == "list":
        p = _extract_path(args)
        pat = str(args.get("pattern") or "").strip()
        target = _basename(p) if p else ""
        if not target:
            if pat and pat != "*":
                return t(f"Looking for {pat} in project folders", f"Etsin {pat} projektikansioista")
            return t("Looking in project folders", "Katson projektikansioita")
    else:
        p = _extract_path(args)
        target = _basename(p) if p else ""
        if not target:
            fallback = {
                "read": ("Reading file", "Luen tiedostoa"),
                "edit": ("Editing file", "Muokkaan tiedostoa"),
                "write": ("Writing file", "Kirjoitan tiedostoa"),
            }.get(kind)
            if fallback:
                return t(*fallback)
    en, fi = KINDS[kind]
    return t(en.format(target), fi.format(target)).strip().rstrip(":")


def _unpack_mcp(tool: str, args: dict) -> tuple[str, dict]:
    """Unwrap call_mcp_tool / mcp__server__tool into (inner_tool_name, inner_args)."""
    import json
    if tool == "call_mcp_tool":
        inner = str(args.get("ToolName") or args.get("tool_name") or args.get("name") or "").strip()
        raw = args.get("Arguments") or args.get("arguments") or {}
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except ValueError:
                raw = {}
        return inner, (raw if isinstance(raw, dict) else {})
    if tool.startswith("mcp__"):
        return tool.split("__")[-1], args
    return "", {}


def describe_step(tool: str, args: dict | None = None, step_type: str = "") -> str | None:
    """Rich human-readable line for Live Steps (covers CLI tools, MCP tools, API tools, subagents, and status updates).
    Returns None for empty / internal metadata steps so Live Steps never shows useless 'Task' rows."""
    tool = (tool or "").strip()
    args = args if isinstance(args, dict) else {}
    if tool == "orbi_run_command":          # OpenCode's name for Orbi's shell tool
        tool = "run_command"

    # 1. Standard file / shell / web tools
    std = describe(tool, args)
    if std:
        return std

    # 2. Direct friendly tools (used by Gemini / OpenRouter / Claude API brains without mcp__ prefix)
    if tool in MCP_FRIENDLY:
        return _format_mcp_friendly(tool, args)

    # 3. MCP tool calls (call_mcp_tool or mcp__orbi__*)
    if tool == "call_mcp_tool" or tool.startswith("mcp__"):
        inner, iargs = _unpack_mcp(tool, args)
        if not inner:
            return None
        if inner == "run_command":          # Orbi's own shell tool (orbi_shell.py, 26 Nov)
            return describe(inner, iargs)
        if inner in MCP_FRIENDLY:
            return _format_mcp_friendly(inner, iargs)
        # Unknown MCP tool: humanize name + first helpful parameter
        nice = inner.replace("_", " ").capitalize()
        hint = _first(iargs, ("name", "app", "path", "file_path", "folder", "query", "url", "task", "project"))
        if hint:
            hint = _basename(hint) if ("\\" in hint or "/" in hint) else _short(hint, 45)
            return f"{nice}: {hint}"
        return nice

    # 4. Antigravity / Claude status & subagent tools
    low = tool.lower()
    if low == "update_focus":
        f = _short(str(args.get("focus") or ""), 75)
        return f or None
    if low == "update_steps":
        items = args.get("steps") or []
        if isinstance(items, list):
            active = [s.get("title") for s in items if isinstance(s, dict) and s.get("status") == "in_progress" and s.get("title")]
            if active:
                return _short(str(active[0]), 75)
        return None
    if low in ("invoke_subagent", "agent", "task"):
        role = _first(args, ("Role", "role", "subagent_type", "description", "Description"))
        prompt = _first(args, ("Prompt", "prompt"))
        if role:
            return t(f"Helper ({_short(role, 55)})", f"Apuri ({_short(role, 55)})")
        if prompt:
            return t(f"Helper: {_short(prompt, 55)}", f"Apuri: {_short(prompt, 55)}")
        return None

    # 5. Empty tool name (internal checkpoint / thinking metadata) -> skip!
    if not tool:
        return None

    # 6. Any other named tool: humanize + file/command/query hint
    nice = tool.replace("_", " ").capitalize()
    p = _extract_path(args)
    if p:
        return f"{nice}: {_basename(p)}"
    q = _first(args, CMD_KEYS + QUERY_KEYS + ("description", "title", "name"))
    if q:
        return f"{nice}: {_short(q, 55)}"
    return nice


def _fmt_size(n: int) -> str:
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n} B"


def describe_detail(tool: str, args: dict | None = None) -> str:
    """Human-readable expanded explanation for clicking a step open in the UI (empty if nothing useful is known)."""
    tool = (tool or "").strip()
    args = args if isinstance(args, dict) else {}
    if tool == "orbi_run_command":
        tool = "run_command"
    if tool == "call_mcp_tool" or tool.startswith("mcp__"):
        inner, iargs = _unpack_mcp(tool, args)
        if inner:
            tool, args = inner, iargs

    lines: list[str] = []
    kind = TOOL_KIND.get(tool)

    if tool == "claim_app":
        lines.append(t(
            "Reserving this project folder so only one AI edits it at a time.",
            "Varataan projektikansio, jotta vain yksi tekoäly muokkaa sitä kerrallaan.",
        ))
        pf = str(args.get("project_folder") or "").strip()
        app = str(args.get("app") or "").strip()
        task = str(args.get("task") or "").strip()
        if pf:
            lines.append(f"{t('Folder', 'Kansio')}: {pf}")
        if app and app != ".":
            lines.append(f"{t('App', 'Sovellus')}: {app}")
        if task:
            lines.append(f"{t('Task', 'Tehtävä')}: {_short(task, 160)}")
        if args.get("force"):
            lines.append(t("Force-claiming over an existing lock.", "Ohitetaan aiempi lukitus."))
        return "\n".join(lines)

    if kind == "list":
        folder = _extract_path(args)
        pat = str(args.get("pattern") or "").strip()
        lines.append(f"{t('Folder', 'Kansio')}: {folder or t('All configured project folders', 'Kaikki projektikansiot')}")
        if pat and pat != "*":
            lines.append(f"{t('Filter', 'Suodatin')}: {pat}")
        return "\n".join(lines)

    if kind == "read":
        p = _extract_path(args)
        if p:
            lines.append(f"{t('File', 'Tiedosto')}: {p}")
        s_line = _first_ci(args, ("start_line", "startline", "offset", "from_line"))
        m_lines = _first_ci(args, ("max_lines", "maxlines", "limit"))
        e_line = _first_ci(args, ("end_line", "endline", "to_line"))
        if s_line and e_line:
            lines.append(f"{t('Lines', 'Rivit')}: {s_line}–{e_line}")
        elif s_line and m_lines:
            lines.append(f"{t('Lines', 'Rivit')}: {t(f'from line {s_line} (up to {m_lines} lines)', f'riviltä {s_line} (enint. {m_lines} riviä)')}")
        elif s_line:
            lines.append(f"{t('From line', 'Riviltä')}: {s_line}")
        return "\n".join(lines)

    if kind == "write":
        p = _extract_path(args)
        if p:
            lines.append(f"{t('File', 'Tiedosto')}: {p}")
        content = args.get("content") or args.get("CodeContent")
        if isinstance(content, str):
            line_cnt = content.count("\n") + (1 if content else 0)
            lines.append(t(
                f"Writing {line_cnt} lines ({_fmt_size(len(content.encode('utf-8')))})",
                f"Kirjoitetaan {line_cnt} riviä ({_fmt_size(len(content.encode('utf-8')))})",
            ))
        desc = str(args.get("Description") or "").strip()
        if desc:
            lines.append(_short(desc, 160))
        return "\n".join(lines)

    if kind == "edit":
        p = _extract_path(args)
        if p:
            lines.append(f"{t('File', 'Tiedosto')}: {p}")
        instr = str(args.get("Instruction") or args.get("Description") or "").strip()
        if instr:
            lines.append(_short(instr, 180))
        old_t = args.get("old_text") or args.get("old_string") or args.get("TargetContent")
        new_t = args.get("new_text") or args.get("new_string") or args.get("ReplacementContent")
        if isinstance(old_t, str) and isinstance(new_t, str):
            old_n = old_t.count("\n") + 1
            new_n = new_t.count("\n") + 1
            lines.append(t(
                f"Replacing {old_n} line{'s' if old_n != 1 else ''} with {new_n} line{'s' if new_n != 1 else ''}.",
                f"Korvataan {old_n} riviä ({new_n} uutta riviä).",
            ))
        return "\n".join(lines)

    if kind == "search":
        q = _first(args, QUERY_KEYS)
        folder = _extract_path(args)
        pat = str(args.get("pattern") or "").strip()
        if q:
            lines.append(f"{t('Searching for', 'Haetaan')}: {q}")
        if folder:
            lines.append(f"{t('In folder', 'Kansiossa')}: {folder}")
        if pat and pat != "*" and pat != q:
            lines.append(f"{t('Files', 'Tiedostot')}: {pat}")
        return "\n".join(lines)

    if kind == "run":
        cmd = _first(args, CMD_KEYS)
        cwd = str(args.get("Cwd") or args.get("cwd") or "").strip()
        if cmd:
            lines.append(f"{t('Command', 'Komento')}: {_short(cmd, 240)}")
        if cwd:
            lines.append(f"{t('Folder', 'Kansio')}: {cwd}")
        return "\n".join(lines)

    if kind == "web":
        q = _first(args, QUERY_KEYS)
        if q:
            lines.append(f"{t('Query', 'Haku')}: {q}")
        return "\n".join(lines)

    if kind == "page":
        url = _first(args, URL_KEYS)
        if url:
            lines.append(f"URL: {url}")
        return "\n".join(lines)

    # Generic fallback for skills / MCP tools with readable arguments
    for k, v in args.items():
        if v is None or v == "":
            continue
        label = k.replace("_", " ").capitalize()
        if isinstance(v, (dict, list)):
            continue
        sval = str(v).strip()
        if not sval:
            continue
        if len(sval) > 180:
            lines.append(f"{label}: {_short(sval, 140)} ({len(sval)} chars)")
        else:
            lines.append(f"{label}: {sval}")
        if len(lines) >= 5:
            break
    return "\n".join(lines)


def summarize_result(tool: str, result) -> tuple[str, bool]:
    """Return (short_summary, is_error) for an API tool return value."""
    if isinstance(result, list):
        text = " ".join(str(b.get("text", "")) for b in result if isinstance(b, dict) and b.get("type") == "text").strip()
        has_img = any(isinstance(b, dict) and b.get("type") == "image" for b in result)
        if has_img and not text:
            return t("Captured screenshot.", "Kuvakaappaus otettu."), False
        raw = text
    else:
        raw = str(result or "").strip()

    if not raw:
        return "", False

    low = raw.lower()
    is_err = (
        low.startswith("error:")
        or low.startswith("no such file:")
        or "old_text was found" in low
        or low.startswith("busy:")
        or low.startswith("cannot ")
        or "not inside a project folder" in low
        or "call claim_app" in low
    )

    if is_err:
        return _short(raw.splitlines()[0], 180), True

    kind = TOOL_KIND.get(tool)
    if kind == "list":
        if low == "no files found.":
            return t("No matching files found.", "Tiedostoja ei löytynyt."), False
        file_lines = [ln for ln in raw.splitlines() if ln.strip() and not ln.startswith("...")]
        truncated = any(ln.startswith("...") for ln in raw.splitlines())
        if truncated:
            return t(f"Found {len(file_lines)}+ files.", f"Löytyi {len(file_lines)}+ tiedostoa."), False
        return t(f"Found {len(file_lines)} file{'s' if len(file_lines) != 1 else ''}.",
                 f"Löytyi {len(file_lines)} tiedostoa."), False

    if kind == "read":
        first = raw.splitlines()[0].strip()
        return _short(first, 140), False

    if kind == "search":
        if low == "no matches.":
            return t("No matches found.", "Osumia ei löytynyt."), False
        hit_lines = [ln for ln in raw.splitlines() if ln.strip() and not ln.startswith("...")]
        return t(f"Found {len(hit_lines)} match{'es' if len(hit_lines) != 1 else ''}.",
                 f"Löytyi {len(hit_lines)} osumaa."), False

    if tool == "claim_app":
        return _short(raw.splitlines()[0], 160), False

    first = raw.splitlines()[0].strip()
    return _short(first, 160), False


def run_api_tool_step(brain, name: str, args: dict, runner):
    """Execute an API-brain tool call with accurate start/done/error step events, rich details, and true timing."""
    import time
    t0 = time.time()
    desc = describe_step(name, args) or name
    detail = describe_detail(name, args)
    on_step = getattr(brain, "on_step", None)
    on_step_event = getattr(brain, "on_step_event", None)
    on_tool = getattr(brain, "on_tool", None)

    if on_step:
        try:
            on_step(desc)
        except Exception:
            pass
    if on_step_event:
        try:
            on_step_event({
                "type": "start",
                "name": name,
                "desc": desc,
                "cmd": "",
                "detail": detail,
                "time": t0,
            })
        except Exception:
            pass
    if on_tool:
        try:
            on_tool(name)
        except Exception:
            pass

    try:
        result = runner()
    except Exception as exc:
        dur = round(max(0.01, time.time() - t0), 2)
        if on_step_event:
            try:
                on_step_event({
                    "type": "error",
                    "name": name,
                    "desc": desc,
                    "detail": detail,
                    "result": _short(f"Error: {exc}", 180),
                    "duration": dur,
                })
            except Exception:
                pass
        raise

    dur = round(max(0.01, time.time() - t0), 2)
    res_summary, is_err = summarize_result(name, result)
    if on_step_event:
        try:
            on_step_event({
                "type": "error" if is_err else "done",
                "name": name,
                "desc": desc,
                "detail": detail,
                "result": res_summary,
                "duration": dur,
            })
        except Exception:
            pass
    return result

