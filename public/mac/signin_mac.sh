#!/bin/bash
# Jarvis for Mac: Google sign-in for Antigravity (the AI Jarvis uses). No API key is needed.
# Opens Antigravity in its own Terminal window (it opens the browser for the Google sign-in) and waits until
# the sign-in is saved in the Mac's Keychain, or until you press Enter here.
# Run it again any time:  bash ~/Library/Application\ Support/Jarvis/installer/signin_mac.sh
AGY="$HOME/.local/bin/agy"
FROM_INSTALLER=0; [ "${1:-}" = "--from-installer" ] && FROM_INSTALLER=1
G=$'\033[32m'; GR=$'\033[90m'; Y=$'\033[33m'; R=$'\033[31m'; W=$'\033[97m'; N=$'\033[0m'
say() { echo "  $1"; [ -n "${2:-}" ] && echo "  ${GR}$2${N}"; }

keychain_has() {        # agy keeps the Google sign-in in the Keychain (name not documented: try the known ones)
  security find-generic-password -s gemini -a antigravity >/dev/null 2>&1 ||
  security find-generic-password -s "gemini:antigravity" >/dev/null 2>&1 ||
  security find-generic-password -l "Antigravity CLI" >/dev/null 2>&1
}
answers() {             # sure check: ask Antigravity one tiny question
  "$AGY" -p "Reply with the single word OK" --output-format json --print-timeout 90s 2>/dev/null | grep -q '"SUCCESS"'
}

if [ ! -x "$AGY" ]; then
  say "${R}Antigravity puuttuu. Tuplaklikkaa Install-Jarvis uudelleen.${N}" "Antigravity is missing. Double-click Install-Jarvis again."
  exit 1
fi
if keychain_has; then
  say "${G}OK - olet jo kirjautunut Googleen.${N}" "OK - you are already signed in to Google."
  exit 0
fi

echo ""
say "${G}NYT KIRJAUDUTAAN GOOGLEEN (ilmainen, avainta ei tarvita)${N}" "NOW WE SIGN IN TO GOOGLE (free, no key needed)"
echo ""
say "${W}1. Uusi Pääte-ikkuna aukeaa. Jos se kysyy jotain, paina Enter (return).${N}" "1. A new Terminal window opens. If it asks something, press Enter (return)."
say "${W}2. Selain aukeaa. Valitse Google-tilisi (sama kuin Gmail).${N}" "2. Your browser opens. Pick your Google account (the same as Gmail)."
say "${W}3. Paina 'Salli' / 'Allow' / 'Sign in'.${N}" "3. Press 'Allow' / 'Sign in'."
say "${W}4. Palaa tähän ikkunaan. Se huomaa kirjautumisen itse.${N}" "4. Come back to this window. It notices the sign-in by itself."
say "${Y}   Jos mitään ei tapahdu, paina tässä ikkunassa Enter, kun olet kirjautunut.${N}" \
    "   If nothing happens, press Enter in this window once you have signed in."
echo ""

osascript -e "tell application \"Terminal\" to do script quoted form of \"$AGY\"" >/dev/null 2>&1 \
  || { say "${R}Pääte-ikkunaa ei saatu auki.${N}" "Could not open the Terminal window."; exit 1; }

signed=0
for _ in $(seq 1 450); do                      # up to 15 minutes
  if keychain_has; then signed=1; break; fi
  if read -r -t 2 _; then break; fi            # the user pressed Enter
done
[ $signed = 1 ] || { say "Tarkistan..." "Checking..."; answers && signed=1; }
pkill -x agy >/dev/null 2>&1                   # close the sign-in window's Antigravity (Jarvis isn't running yet)

echo ""
if [ $signed = 1 ]; then
  say "${G}HIENOA! Kirjautuminen onnistui.${N}" "GREAT! The sign-in worked."
  exit 0
fi
say "${Y}Kirjautuminen ei vielä onnistunut. Kokeile uudelleen:${N}" "The sign-in didn't work yet. Try again:"
say "${Y}avaa Pääte (Terminal) ja kirjoita:  bash ~/Library/Application\\ Support/Jarvis/installer/signin_mac.sh${N}"
exit 1
