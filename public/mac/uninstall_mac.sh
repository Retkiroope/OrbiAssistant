#!/bin/bash
# Jarvis for Mac (the shared Jarvis) - uninstaller. Started by Uninstall-Jarvis.command (in the package) or
# ~/Applications/Uninstall Jarvis.command (made by the installer).
# Always removes: Jarvis (~/Library/Application Support/Jarvis, or an older JarvisFree: code, Python, settings, chats), the
# "Jarvis" app (and an older "Jarvis Free" one) + Desktop link, the start-at-login item, the uninstall shortcut, the microphone permission.
# Asks first (default No) for things other programs may also use: Antigravity + its Google sign-in, uv (the
# Python helper), OpenCode, Claude Code.
#
# Test options: --install-dir D --app-dir D --desktop-dir D --agents-dir D --yes --dry-run
set -u
INSTALL="$HOME/Library/Application Support/Jarvis"
OLD_INSTALL="$HOME/Library/Application Support/JarvisFree"
APPS="$HOME/Applications"
DESKTOP="$HOME/Desktop"
AGENTS="$HOME/Library/LaunchAgents"
YES=0; DRY=0; TEST=0
while [ $# -gt 0 ]; do
  case "$1" in
    --install-dir) INSTALL="$2"; TEST=1; shift ;;
    --app-dir) APPS="$2"; TEST=1; shift ;;
    --desktop-dir) DESKTOP="$2"; TEST=1; shift ;;
    --agents-dir) AGENTS="$2"; TEST=1; shift ;;
    --yes) YES=1 ;;
    --dry-run) DRY=1 ;;
  esac
  shift
done
APP="$APPS/Jarvis.app"
OLD_APP="$APPS/Jarvis Free.app"
BIN="$HOME/.local/bin"

G=$'\033[32m'; GR=$'\033[90m'; Y=$'\033[33m'; W=$'\033[97m'; N=$'\033[0m'
say() { echo "  $1"; [ -n "${2:-}" ] && echo "  ${GR}$2${N}"; }
ask() {      # yes = k / kyllä / y / yes / j; anything else (or just return) = no
  echo ""; say "${W}$1${N}" "$2"
  read -r -p "  (k = kyllä / y = yes, return = ei / no) " a
  [[ "$a" =~ ^[[:space:]]*(k|kyl|kyllä|kylla|y|yes|j|ja)[[:space:]]*$ ]]
}
run() { if [ $DRY = 1 ]; then say "${Y}(kuivaharjoitus) $*${N}"; else "$@"; fi; }

clear 2>/dev/null
echo ""
echo "  ${Y}==============================================${N}"
echo "  ${Y}      JARVIS FREE  -  poisto  /  uninstall${N}"
echo "  ${Y}==============================================${N}"
[ $DRY = 1 ] && say "${Y}KUIVAHARJOITUS: mitään ei poisteta.${N}" "DRY RUN: nothing is removed."

if [ $YES != 1 ] && ! ask "Poistetaanko Jarvis tältä koneelta? Myös sen asetukset ja keskustelut poistuvat." \
                          "Remove Jarvis from this computer? Its settings and chats are removed too."; then
  say "${G}Mitään ei poistettu.${N}" "Nothing was removed."
  exit 0
fi

# ---------------------------------------------------------------- the extra questions first
RM_AGY=0; RM_UV=0; RM_OPC=0; RM_CLAUDE=0
[ -x "$BIN/agy" ] && ask "Poistetaanko myös Antigravity (Googlen tekoälyohjelma) ja sen Google-kirjautuminen? Jos jokin muu ohjelma käyttää sitä, vastaa ei." \
                         "Also remove Antigravity (Google's AI program) and its Google sign-in? If another program uses it, answer no." && RM_AGY=1
[ -x "$BIN/uv" ] && ask "Poistetaanko myös uv (apuohjelma, joka asensi Pythonin)? Jos et ole varma, vastaa ei." \
                        "Also remove uv (the helper that installed Python)? If you're not sure, answer no." && RM_UV=1
command -v npm >/dev/null 2>&1 && npm ls -g opencode-ai --depth=0 2>/dev/null | grep -q opencode-ai && \
  ask "Poistetaanko myös OpenCode (ilmaiset tekoälymallit)?" "Also remove OpenCode (the free AI models)?" && RM_OPC=1
[ -x "$BIN/claude" ] && ask "Poistetaanko myös Claude Code (Claude Pro -ohjelma)?" "Also remove Claude Code (the Claude Pro program)?" && RM_CLAUDE=1

echo ""
say "${G}Poistetaan...${N}" "Removing..."

# ---------------------------------------------------------------- 1. close Jarvis + its start-at-login item
run pkill -f "$INSTALL/jarvis/" >/dev/null 2>&1
[ $TEST = 1 ] || run pkill -f "$OLD_INSTALL/jarvis/" >/dev/null 2>&1     # not "$INSTALL/": this script may run from installer/
for PLIST in "$AGENTS/fi.jarvis.public.plist" "$AGENTS/fi.jarvis.free.plist"; do
  if [ -e "$PLIST" ]; then
    [ $TEST = 1 ] || run launchctl unload "$PLIST" >/dev/null 2>&1
    run rm -f "$PLIST"
  fi
done

# ---------------------------------------------------------------- 2. the app, Desktop link, uninstall shortcut
run rm -rf "$APP" "$OLD_APP"
run rm -f "$DESKTOP/Jarvis" "$DESKTOP/Jarvis Free" "$APPS/Uninstall Jarvis.command" "$APPS/Uninstall Jarvis Free.command"
if [ $TEST != 1 ]; then         # forget the microphone permission
  run tccutil reset Microphone fi.jarvis.public >/dev/null 2>&1
  run tccutil reset Microphone fi.jarvis.free >/dev/null 2>&1
fi
say "${G}OK - sovellus ja kuvakkeet poistettu${N}" "OK - app and icons removed"

# ---------------------------------------------------------------- 3. extras the user said yes to
if [ $RM_AGY = 1 ]; then
  run pkill -x agy >/dev/null 2>&1
  run rm -f "$BIN/agy"
  if [ $TEST != 1 ]; then          # the Google sign-in in the Keychain (same names signin_mac.sh looks for)
    run security delete-generic-password -s gemini -a antigravity >/dev/null 2>&1
    run security delete-generic-password -s "gemini:antigravity" >/dev/null 2>&1
    run security delete-generic-password -l "Antigravity CLI" >/dev/null 2>&1
  fi
  say "${G}OK - Antigravity poistettu${N}" "OK - Antigravity removed"
fi
if [ $RM_UV = 1 ]; then
  run rm -f "$BIN/uv" "$BIN/uvx"
  run rm -rf "$HOME/.local/share/uv"
  say "${G}OK - uv poistettu${N}" "OK - uv removed"
fi
if [ $RM_OPC = 1 ]; then
  run npm uninstall -g opencode-ai >/dev/null 2>&1
  say "${G}OK - OpenCode poistettu${N}" "OK - OpenCode removed"
fi
if [ $RM_CLAUDE = 1 ]; then
  run rm -f "$BIN/claude"
  run rm -rf "$HOME/.local/share/claude"
  say "${G}OK - Claude Code poistettu${N}" "OK - Claude Code removed"
fi

# ---------------------------------------------------------------- 4. the Jarvis folder (Python, settings, chats)
run rm -rf "$INSTALL"
[ $TEST = 1 ] || run rm -rf "$OLD_INSTALL"
if [ -e "$INSTALL" ] && [ $DRY != 1 ]; then
  say "${Y}Kansiota ei saatu poistettua: $INSTALL${N}" "The folder could not be removed: $INSTALL"
fi

echo ""
echo "  ${G}==============================================${N}"
say "${G}VALMIS! Jarvis on poistettu.${N}" "DONE! Jarvis has been removed."
echo "  ${G}==============================================${N}"
exit 0
