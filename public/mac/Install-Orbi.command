#!/bin/bash
# Orbi for Mac - double-click this file to install Orbi.
# Tuplaklikkaa tätä tiedostoa asentaaksesi Orbin.
cd "$(dirname "$0")" || exit 1
/bin/bash "files/installer/install_mac.sh" "$@"
echo ""
read -r -p "  Paina Enter sulkeaksesi / Press Enter to close " _
