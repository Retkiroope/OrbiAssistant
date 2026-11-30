# AGENTS.md — Orbi for Windows (Developer Guide)

> **Scope note:** These instructions apply **only when developing or modifying Orbi's codebase (`AHK\orbi`)**. If you are running inside `orbi\antigravity\` as Orbi's runtime voice assistant answering ordinary user/PC requests, follow `antigravity\AGENTS.md` instead and never edit `antigravity\AGENTS.md` or `claude_pro\system_prompt.txt` by hand (Orbi generates them at runtime).

## User & Workflow Rules
- The user (Timi) is Finnish: write short, simple, plain sentences. Times: Finland time (`Europe/Helsinki`).
- **Read `..\HANDOFF.md` line 1 first** before project work, check `..\WORKING_NOW.json` for active app locks before editing, and **log every meaningful change** at the top of `..\HANDOFF.md` (`## Log` + line 1 `LAST EDIT: ...`).
- Never open, print, or edit `.env` or `..\Hack\`. API keys live in Windows Credential Manager (`engine\keystore.py`), never in files.
- CLI brains (`claude_pro`, `antigravity`) must **never** fall back to paid API keys automatically.

---

## Architecture (`AHK\orbi`)
Orbi Windows shares one headless Python engine (`engine\`) across its desktop frontends:
1. **Engine & Brains (`engine\`):**
   - `orbi_engine.py`: Headless `Engine(emit)` controller wrapping `core.Assistant`, `recorder.py`, `voice.py`, `chats.py`, `locks.py`, `steps.py`, `local_ai.py`, `wake_word.py`.
   - Brains: `brain_claude_pro.py` (Claude Code CLI), `brain_antigravity.py` (`agy` CLI), `brain_smart.py` (Claude API), `brain_gemini.py` (Gemini REST), `brain_openrouter.py` (OpenRouter Free), `brain_opencode.py`.
   - PC & Project Tools: `skills.py`, `tool_table.py`, `file_tools.py`, `orbi_mcp.py` (`127.0.0.1` MCP server for CLI brains), `uia_control.py`, `gui_control.py`, `watch.py`.
2. **Compose Multiplatform Desktop Frontend (`Start Orbi Compose.bat` + `engine\desktop_host.py` <-> `..\orbi-android\desktop\`):**
   - `Start Orbi Compose.bat`: Launches the shared Kotlin + Compose Multiplatform Desktop UI (`:desktop:run` in `..\orbi-android`; supports `--minimized`, `--allow-multi`, `--orbi-dir`).
   - `engine\desktop_host.py`: Loopback-only (`127.0.0.1:<ephemeral>`) HTTP + SSE host spawned as a managed child process by `DesktopPythonBridge.kt`. Emits `ORBI_DESKTOP_READY <json>` on stdout, redirects subsequent logs to `orbi_desktop_log.txt`, enforces Bearer token auth + `Origin`-header CSRF rejection (`403 origin_forbidden`), and exits cleanly on `/desktop/shutdown` or stdin EOF.
   - Keep `/api/*` and `/desktop/*` routes + SSE events (`snapshot`, `state`, `message`, `step`, `info`, `timer`, `queue`, `confirm`, `confirm_done`, `chat_reset`, `draft`, `submit_draft`, `usage`, `local_ai`, `remote`, `ui_action`, `popup`, `quit`) synced with `DesktopPythonBridge.kt` and `DesktopOrbiController.kt`.
3. **WebView2 Tactile Nocturne UI (`OrbiWeb.pyw` / `engine\orbi_web.py` + `web\`):**
   - `web\src\`: React + TypeScript + Vite UI (`App.tsx`, `Screens.tsx`, `components\ChatView.tsx`, `OrbiOrb.tsx`, `InlineSteps.tsx`, `SandboxCanvas.tsx`, `SpeechReviewBar.tsx`, `RemotePanel.tsx`, `ActivityDrawer.tsx`).
   - `web\src\bridge.ts`: Single bridge to Python `pywebview` API. Keep existing desktop Python bridge contracts intact when changing UI components, and rebuild `web\dist\index.html` after any `web\src\` edit.
4. **Classic PySide6 Window (`Orbi.pyw` / `app.py` / `win_*.py` / `ui_*.py`):**
   - Existing Qt desktop window + `VoicePopup` while minimized + `PauseKey.pyw` global open-key helper.
5. **Phone Remote Server (`engine\remote_server.py` + `engine\remote_server_sse.py`):**
   - LAN HTTP + SSE server (`api: 2`, default `0.0.0.0:8765`) for **Orbi Android** (`..\orbi-android`) and mobile browser fallback (`http://<ip>:8765/#pin=<6-digit-pin>`).
   - **Contract:** `..\REMOTE_CONTRACT.md` — never break endpoint/SSE parity with `..\orbi-android`!
6. **Public Edition (`public\build_public.py` + `engine\edition.py`):**
   - Builds `public\dist\Orbi.zip` and `Orbi-Mac.zip` with `PUBLIC_EDITION.txt` (strips personal/home/project-handoff files in `SKIP_CODE`). Only rebuild zips when the user asks.

---

## Build & Test Commands
- **Launch Compose Desktop App:** `.\Start Orbi Compose.bat` (pass `--minimized` or `--allow-multi` as needed)
- **Run all Python unit tests:** `python -m unittest discover -s tests` (or `run_tests.bat`)
- **Run Loopback Desktop Host tests:** `python -m unittest discover -s tests -p "test_desktop_host.py"`
- **Run Phone Remote tests:** `python -m unittest discover -s tests -p "test_remote.py"`
- **Quick syntax check (never block waiting on GUI windows):** `python -m py_compile Orbi.pyw engine\orbi_engine.py engine\desktop_host.py engine\remote_server.py`
- **Rebuild Web UI (`web\dist\index.html`):**
  ```powershell
  cd web
  npm run build
  ```

---

## Cross-Repo Contract Parity (`..\orbi-android`)
- **Phone Remote (`api: 2`):** Keep `engine\remote_server.py` + `remote_server_sse.py` 100% synced with `..\REMOTE_CONTRACT.md` and `..\orbi-android\shared\src\commonMain\kotlin\com\example\orbi\remote\*`.
- **Compose Desktop Host IPC:** Keep `engine\desktop_host.py` + `Start Orbi Compose.bat` 100% synced with `..\orbi-android\desktop\src\main\kotlin\com\example\orbi\desktop\DesktopPythonBridge.kt` and `DesktopOrbiController.kt`.
