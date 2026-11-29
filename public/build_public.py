"""Builds the one shareable Jarvis (called just "Jarvis") from the normal Jarvis code, for Windows and for Mac.
It replaced the separate Jarvis Free and Jarvis Plus (user, 25 Nov): one package with a "Free models / All models"
switch in Settings (edition.py). Full shell access is OFF by default there; the user's own Jarvis keeps full shell.

    python build_public.py    -> dist\\Jarvis.zip and dist\\Jarvis-Mac.zip

What goes in (both):
- every Jarvis code file (*.py, *.pyw), icon, the shared look (AHK\\shared)
- a PUBLIC_EDITION.txt marker file (edition.py: no projects, Documents only, shell off by default)
- a clean config.json (config_public.json): no paths, no memory, no chats, no word fixes, no keys
Windows: Jarvis.exe launcher, make_shortcut.ps1, Install-Jarvis.bat / Uninstall-Jarvis.bat + installer\\*.ps1, OHJE.html / GUIDE.html.
Mac: icon.icns, Install-Jarvis.command / Uninstall-Jarvis.command + installer/*.sh (mac\\), OHJE-Mac.html / GUIDE-Mac.html; the zip keeps the
"executable" mark on the scripts (Mac's Archive Utility needs it to run them).
What stays out: tests, chats, memory, word fixes, usage, logs, .env, suggestions, README, probe/diag files,
the antigravity / claude_pro / gemini_cli work folders.
"""
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent          # jarvis\public
JARVIS = HERE.parent                            # jarvis
SHARED = JARVIS.parent / "shared"               # AHK\shared
DIST = HERE / "dist"

CODE = ("*.py", "*.pyw")
SKIP_CODE = {"diag.py",
             # home devices (IKEA lights, Home window) & beta phone remote stay in the user's own Orbi
             "tradfri_lights.py", "ui_home.py", "remote_server.py", "remote_server_sse.py"}
# words that must never be in the family zip (user's own paths and data)
PRIVATE = re.compile(r"timih|OneDrive\\\\Desktop\\\\AHK|HyperX", re.I)
# keys / secrets that must never be in any zip (Claude key, Google key, other API keys)
SECRET = re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9]{32,}")
# files that hold the user's own data: never shipped (the clean config.json / memory.json are written by copy_app)
NEVER = {".env", "chats.json", "usage.json", "word_fixes.json", "suggestions.json", "watch_log.txt", "voice_log.txt",
         "pause_key_log.txt", "error.txt", "timing_log.txt", "agy_probe.txt"}
EXEC = (".command", ".sh")                      # Mac: these must stay runnable

MAC_APPS = {"chrome": "Google Chrome", "browser": "Safari", "safari": "Safari", "firefox": "Firefox",
            "notepad": "TextEdit", "muistio": "TextEdit", "textedit": "TextEdit", "calculator": "Calculator",
            "laskin": "Calculator", "finder": "Finder", "file explorer": "Finder", "settings": "System Settings",
            "asetukset": "System Settings", "spotify": "Spotify", "music": "Music", "musiikki": "Music",
            "photos": "Photos", "kuvat": "Photos", "mail": "Mail", "calendar": "Calendar", "kalenteri": "Calendar"}


def copy_app(out: Path, mac: bool) -> Path:
    app = out / "files"
    dst = app / "jarvis"
    dst.mkdir(parents=True)
    for pattern in CODE:
        for f in JARVIS.glob(pattern):
            if f.name not in SKIP_CODE:
                shutil.copy2(f, dst / f.name)
    eng_src = JARVIS / "engine"
    if eng_src.is_dir():
        eng_dst = dst / "engine"
        eng_dst.mkdir()
        for f in eng_src.glob("*.py"):
            if f.name not in SKIP_CODE:
                shutil.copy2(f, eng_dst / f.name)
    web_dist = JARVIS / "web" / "dist"
    if not (web_dist / "index.html").is_file():
        raise FileNotFoundError(f"Built WebView2 UI missing: {web_dist / 'index.html'}")
    shutil.copytree(web_dist, dst / "web" / "dist")
    shutil.copy2(JARVIS / "icon.ico", dst / "icon.ico")
    (dst / "PUBLIC_EDITION.txt").write_text("The public Jarvis (Free / All models switch). See edition.py.\n",
                                            encoding="utf-8")
    cfg = json.loads((HERE / "config_public.json").read_text(encoding="utf-8"))
    if mac:
        cfg["talk_key"] = 0xA5                  # Right Option (most Macs have no right Control)
        cfg["app_aliases"] = MAC_APPS
        shutil.copy2(HERE / "mac" / "requirements_mac.txt", dst / "requirements.txt")
        make_icns(JARVIS / "icon.ico", dst / "icon.icns")
    else:
        for name in ("Orbi.exe", "make_shortcut.ps1"):
            shutil.copy2(JARVIS / name, dst / name)
        shutil.copy2(HERE / "requirements_public.txt", dst / "requirements.txt")
    (dst / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    (dst / "memory.json").write_text("[]", encoding="utf-8")
    if SHARED.is_dir():
        shutil.copytree(SHARED, app / "shared", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return app


def make_icns(ico: Path, icns: Path) -> None:
    try:
        from PIL import Image
        img = Image.open(ico)
        img = img.resize((512, 512)) if max(img.size) < 512 else img
        img.save(icns, format="ICNS")
    except Exception as e:
        print(f"  (no Mac icon: {e})")


def copy_installer(out: Path, mac: bool) -> None:
    inst = out / "files" / "installer"
    inst.mkdir(parents=True)
    if mac:
        for name in ("install_mac.sh", "signin_mac.sh", "uninstall_mac.sh"):
            text = (HERE / "mac" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
            (inst / name).write_bytes(text.encode("utf-8"))
        for name in ("Install-Orbi.command", "Uninstall-Orbi.command"):
            text = (HERE / "mac" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
            (out / name).write_bytes(text.encode("utf-8"))
        guides = {"OHJE-Mac.html": "OHJE.html", "GUIDE-Mac.html": "GUIDE.html"}
    else:
        for f in (HERE / "installer").glob("*.ps1"):        # Windows PowerShell 5.1 needs a BOM to read ä/ö right
            (inst / f.name).write_text(f.read_text(encoding="utf-8-sig"), encoding="utf-8-sig")
        for name in ("Install-Orbi.bat", "Uninstall-Orbi.bat"):
            shutil.copy2(HERE / name, out / name)
        guides = {"OHJE.html": "OHJE.html", "GUIDE.html": "GUIDE.html"}
    for src, name in guides.items():
        shutil.copy2(HERE / src, out / name)


def check_private(out: Path) -> list:
    """Files in the build that still hold the user's own paths/names (should be none)."""
    bad = []
    for f in out.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".py", ".pyw", ".json", ".txt", ".ps1", ".bat", ".html", ".md",
                                                ".sh", ".command"):
            text = f.read_text(encoding="utf-8", errors="ignore")
            bad += [f"{f.relative_to(out)}: {m.group(0)}" for m in PRIVATE.finditer(text)]
            bad += [f"{f.relative_to(out)}: looks like a key ({m.group(0)[:6]}...)" for m in SECRET.finditer(text)]
        if f.is_file() and (f.name.lower() in NEVER or f.name.lower().endswith("_log.txt")):
            bad.append(f"{f.relative_to(out)}: private file")
    return bad


def make_zip(out: Path, name: str, root: str = "Jarvis") -> Path:
    z = DIST / name
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(out.rglob("*")):
            if not f.is_file():
                continue
            info = zipfile.ZipInfo.from_file(f, Path(root) / f.relative_to(out))
            info.create_system = 3                  # Unix permissions, so a Mac keeps the scripts runnable
            info.external_attr = (0o100755 if f.suffix in EXEC else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, f.read_bytes())
    return z


def build(mac: bool) -> int:
    root = "Jarvis"           # called just "Jarvis", the public version (user, 25 Nov)
    out = DIST / (root + ("-Mac" if mac else ""))
    if out.exists():
        shutil.rmtree(out)
    copy_app(out, mac)
    copy_installer(out, mac)
    bad = check_private(out)
    if bad:
        print("STOP: private things found in the build:\n  " + "\n  ".join(bad))
        return 1
    z = make_zip(out, root + ("-Mac.zip" if mac else ".zip"), root)
    files = sum(1 for f in out.rglob("*") if f.is_file())
    print(f"OK ({root} {'Mac' if mac else 'Windows'}): {files} files -> {z} ({z.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(build(False) or build(True))
