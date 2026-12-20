#!/usr/bin/env bash
# PC Monitor for Linux: uninstaller. Removes the app, its menu entry and login start,
# and the firewall rule if the installer added one. Asks before deleting the settings.
# Left in place: system packages (other apps may use them), MangoHud and its game logs.
set -u
DEST="$HOME/.local/share/pc-monitor"
CONF="$HOME/.config/pc-monitor"
DESKTOP_ID=local.PCMonitor
PORT=8765
PRIVATE_NETS="10.0.0.0/8 172.16.0.0/12 192.168.0.0/16"

# Started from the menu (no terminal): reopen in a terminal so it can ask.
if [ ! -t 0 ] && [ ! -t 1 ] && [ -z "${PCM_IN_TERMINAL:-}" ]; then
    export PCM_IN_TERMINAL=1
    self=$(readlink -f "$0")
    for t in "konsole -e" "gnome-terminal --" "kgx --" "ptyxis --" "xfce4-terminal -x" \
             "mate-terminal -x" "lxterminal -e" "tilix -e" "alacritty -e" "kitty" \
             "wezterm start --" "foot" "xterm -e" "x-terminal-emulator -e"; do
        set -- $t
        if command -v "$1" >/dev/null 2>&1; then exec "$@" bash "$self"; fi
    done
    exit 1
fi

pause() { [ "${PCM_IN_TERMINAL:-}" = 1 ] && { printf '\nPress Enter to close this window. '; read -r _; }; }
ask() {   # ask "question" Y|N
    local hint ans
    if [ "$2" = Y ]; then hint="[Y/n]"; else hint="[y/N]"; fi
    while true; do
        printf '%s %s ' "$1" "$hint"
        read -r ans || ans=""
        case "${ans:-$2}" in [Yy]*) return 0 ;; [Nn]*) return 1 ;; esac
    done
}

echo "This removes PC Monitor from this PC."
if ! ask "Uninstall PC Monitor?" N; then echo "Nothing was changed."; pause; exit 0; fi

pkill -f "$DEST/(pc-monitor|app\.py|server\.py)" 2>/dev/null && sleep 1

fw=$(grep -s '^firewall=' "$CONF/install.conf" | cut -d= -f2-)
if [ -n "$fw" ]; then
    echo "Removing the phone viewing firewall rule (your password may be asked for):"
    case $fw in
        ufw)
            for net in $PRIVATE_NETS; do
                sudo ufw delete allow from "$net" to any port $PORT proto tcp >/dev/null
            done ;;
        firewalld:*)
            for net in $PRIVATE_NETS; do
                sudo firewall-cmd -q --permanent --zone="${fw#firewalld:}" --remove-rich-rule="rule family=ipv4 source address=$net port port=$PORT protocol=tcp accept" 2>/dev/null
            done
            sudo firewall-cmd -q --reload ;;
    esac
fi

rm -f "$HOME/.local/share/applications/$DESKTOP_ID.desktop" \
      "$HOME/.config/autostart/$DESKTOP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/pc-monitor.svg"
[ "$(readlink "$HOME/.local/bin/pc-monitor" 2>/dev/null)" = "$DEST/pc-monitor" ] && rm -f "$HOME/.local/bin/pc-monitor"
rm -f "$CONF/install.conf"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null
rm -rf "$DEST"

if [ -d "$CONF" ] && ask "Also delete your PC Monitor settings?" N; then rm -rf "$CONF"; fi
echo "PC Monitor is uninstalled."
echo "MangoHud, its settings and game logs were left in place."
pause
