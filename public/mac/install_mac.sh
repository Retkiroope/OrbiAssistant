#!/bin/bash
# Jarvis for Mac (the shared Jarvis) - installer. Started by Install-Jarvis.command (double-click).
# Installs (no admin password needed, everything stays in your user folder):
#   Jarvis           -> ~/Library/Application Support/Jarvis   (code, settings, chats; an older JarvisFree is moved here)
#   Python 3.11      -> through uv (astral.sh), into Jarvis/venv
#   Antigravity CLI  -> ~/.local/bin/agy (Google's installer)
#   "Jarvis" app      -> ~/Applications/Jarvis.app + a link on the Desktop (older packages: "Jarvis Free",
#                        removed on update)
# then the Google sign-in. Safe to run again (repairs / updates, keeps chats and settings).
#
# Test options: --install-dir D --app-dir D --desktop-dir D --skip-python --skip-agy --install-local-ai --local-ai-model M --skip-signin --no-start
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"            # .../files/installer
FILES="$(dirname "$HERE")"                       # .../files
INSTALL="$HOME/Library/Application Support/Jarvis"
OLD_INSTALL="$HOME/Library/Application Support/JarvisFree"   # older "Jarvis Free" packages
APPS="$HOME/Applications"
DESKTOP="$HOME/Desktop"
SKIP_PY=0; SKIP_AGY=0; SKIP_SIGNIN=0; NO_START=0; INSTALL_LOCAL_AI=0; LOCAL_AI_MODEL="qwen2.5:3b"
while [ $# -gt 0 ]; do
  case "$1" in
    --install-dir) INSTALL="$2"; shift ;;
    --app-dir) APPS="$2"; shift ;;
    --desktop-dir) DESKTOP="$2"; shift ;;
    --skip-python) SKIP_PY=1 ;;
    --skip-agy) SKIP_AGY=1 ;;
    --install-local-ai) INSTALL_LOCAL_AI=1 ;;
    --local-ai-model) LOCAL_AI_MODEL="$2"; shift ;;
    --skip-signin) SKIP_SIGNIN=1 ;;
    --no-start) NO_START=1 ;;
  esac
  shift
done
APP="$APPS/Jarvis.app"
OLD_APP="$APPS/Jarvis Free.app"
UV="$HOME/.local/bin/uv"
AGY="$HOME/.local/bin/agy"
VENV="$INSTALL/venv"
KEEP="config.json chats.json memory.json word_fixes.json usage.json"
STEP=0; TOTAL=6

G=$'\033[32m'; DG=$'\033[2;32m'; GR=$'\033[90m'; R=$'\033[31m'; Y=$'\033[33m'; N=$'\033[0m'
say()  { echo "  $1"; [ -n "${2:-}" ] && echo "  ${GR}$2${N}"; }
step() { STEP=$((STEP+1)); echo ""; echo "  ${G}[$STEP/$TOTAL]  $1${N}"; echo "          ${DG}$2${N}"; }
ok()   { echo "  ${G}OK - $1${N}"; echo "  ${GR}OK - $2${N}"; }
fail() {
  echo ""; echo "  ${R}VIRHE: $1${N}"; echo "  ${R}ERROR: $2${N}"
  say "${Y}Ota kuva tästä ikkunasta ja lähetä se sille, joka antoi sinulle Jarviksen.${N}" \
      "Take a picture of this window and send it to the person who gave you Jarvis."
  exit 1
}

clear 2>/dev/null
echo ""
echo "  ${G}==============================================${N}"
echo "  ${G}      JARVIS  -  asennus  /  install${N}"
echo "  ${G}==============================================${N}"
say "Tämä kestää noin 5-10 minuuttia. Älä sulje tätä ikkunaa." "This takes about 5-10 minutes. Don't close this window."

# ---------------------------------------------------------------- 1. Jarvis files
step "Kopioidaan Jarvis" "Copying Jarvis"
if [ -d "$OLD_INSTALL" ] && [ ! -e "$INSTALL" ]; then        # older package: keep chats + settings, new Python below
  pkill -f "$OLD_INSTALL/jarvis/" >/dev/null 2>&1
  launchctl unload "$HOME/Library/LaunchAgents/fi.jarvis.free.plist" >/dev/null 2>&1
  rm -f "$HOME/Library/LaunchAgents/fi.jarvis.free.plist"
  mv "$OLD_INSTALL" "$INSTALL" && rm -rf "$INSTALL/venv"
  say "Vanha Jarvis siirretty uuteen kansioon (keskustelut säilyvät)." "Old Jarvis moved to the new folder (chats kept)."
fi
mkdir -p "$INSTALL/jarvis" || fail "Kansiota ei voitu tehdä." "Could not make the folder."
for f in "$FILES/jarvis/"* ; do
  name="$(basename "$f")"
  if [[ " $KEEP " == *" $name "* ]] && [ -e "$INSTALL/jarvis/$name" ]; then continue; fi   # keep chats / settings
  cp -R "$f" "$INSTALL/jarvis/" || fail "Kopiointi epäonnistui." "Copying failed."
done
rm -rf "$INSTALL/shared" "$INSTALL/installer"
if [ -d "$FILES/shared" ]; then cp -R "$FILES/shared" "$INSTALL/shared" || fail "Kopiointi epäonnistui." "Copying failed."; fi
cp -R "$HERE" "$INSTALL/installer" || fail "Kopiointi epäonnistui." "Copying failed."
command -v xattr >/dev/null && xattr -dr com.apple.quarantine "$INSTALL" 2>/dev/null
ok "Jarvis kopioitu" "Jarvis copied"

# ---------------------------------------------------------------- 2. Python (uv, no admin needed)
step "Python (ohjelma, jolla Jarvis toimii)" "Python (the program Jarvis runs on)"
if [ $SKIP_PY = 1 ]; then say "ohitettu" "skipped"
else
  if [ ! -x "$UV" ]; then
    say "Ladataan..." "Downloading..."
    curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 INSTALLER_NO_MODIFY_PATH=1 sh >/dev/null \
      || fail "Lataus epäonnistui. Onko netti päällä?" "Download failed. Is the internet on?"
  fi
  [ -x "$VENV/bin/python" ] || "$UV" venv --python 3.11 "$VENV" >/dev/null 2>&1 \
    || fail "Pythonin asennus epäonnistui." "Installing Python failed."
  ok "Python valmis" "Python ready"
fi

# ---------------------------------------------------------------- 3. Python packages
step "Jarviksen osat (puhe, ääni, ikkuna)" "Jarvis's parts (speech, voice, window)"
if [ $SKIP_PY = 1 ]; then say "ohitettu" "skipped"
else
  say "Tämä on pisin vaihe, odota rauhassa..." "This is the longest step, please wait..."
  "$UV" pip install --python "$VENV/bin/python" -q -r "$INSTALL/jarvis/requirements.txt" \
    || fail "Osien asennus epäonnistui." "Installing the parts failed."
  ok "Osat asennettu" "Parts installed"
fi

# ---------------------------------------------------------------- 4. Antigravity
step "Antigravity (Googlen tekoäly)" "Antigravity (Google's AI)"
if [ $SKIP_AGY = 1 ]; then say "ohitettu" "skipped"
elif [ -x "$AGY" ]; then ok "Antigravity on jo asennettu" "Antigravity is already installed"
else
  curl -fsSL https://antigravity.google/cli/install.sh | bash >/dev/null 2>&1
  [ -x "$AGY" ] || fail "Antigravity ei asentunut." "Antigravity did not install."
  ok "Antigravity asennettu" "Antigravity installed"
fi

# Optional Local AI (Ollama + small local model) - DEFAULT OFF
if [ $INSTALL_LOCAL_AI = 0 ] && [ $NO_START = 0 ] && [ -t 0 ]; then
  echo ""
  say "Valinnainen: Paikallinen tekoäly (Ollama + $LOCAL_AI_MODEL, ~1.9 Gt). Oletuksena POIS." \
      "Optional: Local AI (Ollama + $LOCAL_AI_MODEL, ~1.9 GB) for smarter offline commands. Default OFF."
  read -r -p "  Asennetaanko paikallinen tekoäly nyt? / Install Local AI now? [y/N] " _ans
  case "$_ans" in
    y|Y|yes|YES|k|K|kyll*) INSTALL_LOCAL_AI=1 ;;
  esac
fi
if [ $INSTALL_LOCAL_AI = 1 ]; then
  if ! command -v ollama >/dev/null 2>&1; then
    if command -v brew >/dev/null 2>&1; then
      say "Asennetaan Ollama (Homebrew)..." "Installing Ollama (Homebrew)..."
      brew install ollama >/dev/null 2>&1 || true
    fi
  fi
  if command -v ollama >/dev/null 2>&1; then
    (ollama serve >/dev/null 2>&1 &)
    sleep 2
    say "Ladataan paikallinen malli ($LOCAL_AI_MODEL)..." "Downloading local model ($LOCAL_AI_MODEL)..."
    if ollama pull "$LOCAL_AI_MODEL"; then
      "$VENV/bin/python" -c "import json,pathlib; p=pathlib.Path('$INSTALL/jarvis/config.json'); c=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}; c.update({'local_ai_enabled':True,'local_ai_router':True,'local_ai_model':'$LOCAL_AI_MODEL'}); p.write_text(json.dumps(c,indent=2,ensure_ascii=False),encoding='utf-8')" 2>/dev/null || true
      ok "Paikallinen tekoäly asennettu ($LOCAL_AI_MODEL)" "Local AI installed ($LOCAL_AI_MODEL)"
    else
      say "Mallin lataus epäonnistui (voit asentaa myöhemmin Asetuksista)." "Local model download failed (you can install later in Settings)."
    fi
  else
    say "Asenna Ollama osoitteesta ollama.com/download ja ota se käyttöön Asetuksista." "Install Ollama from ollama.com/download, then enable it in Orbi Settings."
  fi
else
  say "Paikallinen tekoäly: ohitettu (oletuksena pois — voit asentaa myöhemmin Asetuksista)" "Local AI: skipped (default off — install anytime in Settings > AI & PC)"
fi

# ---------------------------------------------------------------- 5. The "Jarvis" app
step "Jarvis-sovellus ja työpöytäkuvake" "The Jarvis app and desktop icon"
rm -rf "$APP" "$OLD_APP"
rm -f "$DESKTOP/Jarvis Free" "$APPS/Uninstall Jarvis Free.command"     # older package names
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" || fail "Sovellusta ei voitu tehdä." "Could not make the app."
cat > "$APP/Contents/MacOS/Jarvis" <<EOF
#!/bin/bash
# Starts Jarvis (made by the installer). Jarvis lives in: $INSTALL
cd "$INSTALL/jarvis" || exit 1
exec "$VENV/bin/python" "$INSTALL/jarvis/Orbi.pyw" "\$@"
EOF
chmod +x "$APP/Contents/MacOS/Jarvis"
cp "$INSTALL/jarvis/icon.icns" "$APP/Contents/Resources/icon.icns" 2>/dev/null
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Jarvis</string>
  <key>CFBundleDisplayName</key><string>Jarvis</string>
  <key>CFBundleIdentifier</key><string>fi.jarvis.public</string>
  <key>CFBundleExecutable</key><string>Jarvis</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.5.0</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSMicrophoneUsageDescription</key><string>Jarvis listens while you hold the talk key, so you can speak to it.</string>
  <key>NSAppleEventsUsageDescription</key><string>Jarvis controls the volume, music and power when you ask it to.</string>
</dict>
</plist>
EOF
command -v codesign >/dev/null && codesign --force --deep -s - "$APP" >/dev/null 2>&1    # local signature: macOS remembers the mic permission
command -v xattr >/dev/null && xattr -dr com.apple.quarantine "$APP" 2>/dev/null
mkdir -p "$DESKTOP"
rm -f "$DESKTOP/Jarvis"
ln -s "$APP" "$DESKTOP/Jarvis"
cat > "$APPS/Uninstall Jarvis.command" <<EOF
#!/bin/bash
# Removes Jarvis from this Mac (made by the installer). / Poistaa Jarviksen tältä Macilta.
/bin/bash "$INSTALL/installer/uninstall_mac.sh"
echo ""
read -r -p "  Paina Enter sulkeaksesi / Press Enter to close " _
EOF
chmod +x "$APPS/Uninstall Jarvis.command"
ok "Jarvis-kuvake on nyt työpöydällä" "The Jarvis icon is now on your desktop"

# ---------------------------------------------------------------- 6. Google sign-in
step "Kirjautuminen Google-tilillä" "Sign in with your Google account"
if [ $SKIP_SIGNIN = 1 ]; then say "ohitettu" "skipped"
else /bin/bash "$INSTALL/installer/signin_mac.sh" --from-installer
fi

echo ""
echo "  ${G}==============================================${N}"
say "${G}VALMIS! Avaa Jarvis työpöydän Jarvis-kuvakkeesta.${N}" "DONE! Open Jarvis from the Jarvis icon on your desktop."
say "Kun Mac kysyy lupaa mikrofoniin, paina Salli." "When the Mac asks for the microphone, press Allow."
echo "  ${G}==============================================${N}"
[ $NO_START = 1 ] || open "$APP"
exit 0
