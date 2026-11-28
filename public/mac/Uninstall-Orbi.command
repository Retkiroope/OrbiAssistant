#!/bin/bash
# Orbi for Mac - double-click this file to remove Orbi from this Mac.
# Tuplaklikkaa tätä tiedostoa poistaaksesi Orbin tältä Macilta.
cd "$(dirname "$0")" || exit 1
/bin/bash "files/installer/uninstall_mac.sh" "$@"
echo ""
read -r -p "  Paina Enter sulkeaksesi / Press Enter to close " _
