#!/usr/bin/env bash
# PC Monitor for Linux: installer. PC-Monitor-Linux-Setup.run unpacks the app and runs this.
#
#   --yes       don't ask: use the defaults (or the answers from the last install)
#   --no-open   don't offer to open PC Monitor at the end
#
# Installs for the current user only, into ~/.local/share/pc-monitor, with a menu entry.
# Root (sudo) is used only for the optional system packages and firewall rule, after asking.
# Running a newer installer upgrades in place and keeps the settings.
set -u

SRC=$(cd "$(dirname "$0")" && pwd)
VERSION=$(cat "$SRC/app/VERSION")
DEST="$HOME/.local/share/pc-monitor"
CONF="$HOME/.config/pc-monitor"
STATE="$CONF/install.conf"            # the answers from the last install (key=value)
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"
AUTOSTART="$HOME/.config/autostart"
DESKTOP_ID=local.PCMonitor
PORT=8765
PRIVATE_NETS="10.0.0.0/8 172.16.0.0/12 192.168.0.0/16"   # home networks: phone access only from these

YES=0; OPEN=1
for a in "$@"; do
    case $a in
        --yes|-y) YES=1 ;;
        --no-open) OPEN=0 ;;
        *) echo "unknown option: $a"; exit 2 ;;
    esac
done

# ------------------------------------------------------------------ output
if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; C=$'\e[36m'; N=$'\e[0m'
else B=; G=; Y=; R=; C=; N=; fi
say()  { printf '%s\n' "$*"; }
step() { printf '\n%s== %s%s\n' "$B$C" "$*" "$N"; }
ok()   { printf '  %s✓%s %s\n' "$G" "$N" "$*"; }
warn() { printf '  %s!%s %s\n' "$Y" "$N" "$*"; }
die()  { printf '\n%sPC Monitor was not installed:%s %s\n' "$R$B" "$N" "$*"; exit 1; }

ask() {   # ask "question" Y|N   (returns 0 for yes)
    local hint ans
    if [ "$2" = Y ]; then hint="[Y/n]"; else hint="[y/N]"; fi
    if [ "$YES" = 1 ]; then printf '%s %s %s\n' "$1" "$hint" "$2"; [ "$2" = Y ]; return; fi
    while true; do
        printf '%s%s%s %s ' "$B" "$1" "$N" "$hint"
        read -r ans || ans=""
        case "${ans:-$2}" in [Yy]*) return 0 ;; [Nn]*) return 1 ;; esac
    done
}

prev() {   # prev key default   (an answer from the last install, if there was one)
    local v
    v=$(grep -s "^$1=" "$STATE" | tail -n1 | cut -d= -f2-)
    printf '%s' "${v:-$2}"
}

# ------------------------------------------------------------------ the system
[ "$(id -u)" = 0 ] && die "please run it as yourself, without sudo. It asks for your password when it needs it."
[ "$(uname -m)" = x86_64 ] || die "this PC is $(uname -m); PC Monitor needs a 64-bit Intel/AMD (x86_64) PC."

# in a subshell: os-release has its own VERSION, NAME... that must not replace ours
# shellcheck disable=SC1091
DISTRO=$( [ -r /etc/os-release ] && . /etc/os-release; echo "${PRETTY_NAME:-${NAME:-Linux}}")

if [ -e /run/ostree-booted ] || findmnt -no OPTIONS -T /usr 2>/dev/null | grep -qE '(^|,)ro(,|$)'; then
    PM=readonly   # Bazzite, Silverblue, SteamOS...: the system can't be changed from here
else
    PM=none
    for p in pacman apt-get dnf zypper; do
        if command -v $p >/dev/null 2>&1; then PM=$p; break; fi
    done
fi

pkgs_for() {   # pkgs_for python|window|mangohud
    case "$PM:$1" in
        pacman:python)   echo python ;;
        pacman:window)   echo python-gobject webkit2gtk-4.1 ;;
        apt-get:python)  echo python3 ;;
        apt-get:window)  echo python3-gi gir1.2-webkit2-4.1 ;;
        dnf:python)      echo python3 ;;
        dnf:window)      echo python3-gobject webkit2gtk4.1 ;;
        zypper:python)   echo python3 ;;
        zypper:window)   echo python3-gobject python3-gobject-Gdk typelib-1_0-WebKit2-4_1 ;;
        *:mangohud)      [ "$PM" = readonly ] || [ "$PM" = none ] || echo mangohud ;;
    esac
}

SUDO=
if command -v sudo >/dev/null 2>&1; then SUDO=sudo
elif command -v pkexec >/dev/null 2>&1; then SUDO=pkexec; fi

find_python() {   # the system's Python 3.8+ (not a venv's), or nothing
    local p
    for p in /usr/bin/python3 "$(command -v python3 2>/dev/null)"; do
        if [ -n "$p" ] && [ -x "$p" ] && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
            echo "$p"; return
        fi
    done
}

have_window() {   # GTK 3 + WebKitGTK for Python, needed for PC Monitor's own window
    [ -n "$PY" ] && "$PY" - <<'EOF' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:
    gi.require_version("WebKit2", "4.0")
from gi.repository import WebKit2
EOF
}

firewall() {   # which firewall is switched on: ufw, firewalld or nothing
    if grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf && command -v ufw >/dev/null 2>&1; then echo ufw
    elif systemctl is-active --quiet firewalld 2>/dev/null && command -v firewall-cmd >/dev/null 2>&1; then echo firewalld
    fi
}

# ------------------------------------------------------------------ hello
OLD=$(cat "$DEST/VERSION" 2>/dev/null)
say ""
say "${B}PC Monitor $VERSION for Linux${N}: live CPU, GPU, FPS and temperature dashboard"
if [ -n "$OLD" ]; then say "Upgrading from version $OLD. Your settings are kept."
else say "This installs it for you ($USER) on $DISTRO. It takes about a minute."; fi

PY=$(find_python)
NEED_PKGS=()     # system packages to install (one password prompt for all of them)
ROOT_JOBS=()     # other things that need root, as descriptions
WINDOW=1

if [ -z "$PY" ]; then
    py_pkgs=$(pkgs_for python)
    [ -n "$py_pkgs" ] || die "it needs Python 3.8 or newer, and this system has none that the installer can add. Install python3, then run this again."
    say ""
    say "PC Monitor needs Python 3, which isn't installed. The package is: $py_pkgs"
    ask "Install it now? (asks for your password)" Y || die "it can't run without Python 3."
    # shellcheck disable=SC2206
    NEED_PKGS+=($py_pkgs)
fi

step "Questions (press Enter for the suggested answer)"

if ! have_window; then
    win_pkgs=$(pkgs_for window)
    if [ -n "$win_pkgs" ] && [ -n "$SUDO" ]; then
        say "PC Monitor opens in its own window. That needs these system packages: ${B}$win_pkgs${N}"
        say "Without them it still works, but opens in your web browser instead."
        if ask "Install them? (asks for your password)" Y; then
            # shellcheck disable=SC2206
            NEED_PKGS+=($win_pkgs)
        else
            WINDOW=0
        fi
    else
        WINDOW=0
        say "This system can't add the packages for PC Monitor's own window, so it will open in"
        say "your web browser instead. Everything else works the same."
    fi
    say ""
fi

say "${B}Phone viewing${N}: see the dashboard on your phone or tablet on the same Wi-Fi."
say "Anyone on your home network could open the page; it's read-only."
if ask "Allow phone viewing?" "$(prev phone Y)"; then PHONE=1; else PHONE=0; fi
FW=$(firewall)
FW_OLD=$(prev firewall "")        # e.g. ufw or firewalld:public, if a rule was added before
if [ "$PHONE" = 1 ] && [ -n "$FW" ] && [ "${FW_OLD%%:*}" != "$FW" ]; then
    if [ -n "$SUDO" ]; then
        say "  Your firewall ($FW) is on, so the phone needs a rule: port $PORT, home network only."
        ROOT_JOBS+=("add a firewall rule for phone viewing")
    else
        warn "Your firewall ($FW) is on and can't be changed from here; allow TCP port $PORT from your home network."
    fi
fi
[ "$PHONE" = 0 ] && [ -n "$FW_OLD" ] && ROOT_JOBS+=("remove the phone viewing firewall rule")

say ""
default_login=N; [ -e "$AUTOSTART/$DESKTOP_ID.desktop" ] && default_login=Y
if ask "Start PC Monitor (minimized) when you log in, so it's always watching temperatures?" "$(prev autostart $default_login)"; then
    LOGIN=1; else LOGIN=0; fi

say ""
say "${B}Game FPS and frametimes${N} come from MangoHud, a free overlay for Linux games."
if ask "Set up MangoHud for PC Monitor?" "$(prev fps Y)"; then
    FPS=1
    if ! command -v mangohud >/dev/null 2>&1; then
        mh=$(pkgs_for mangohud)
        if [ -n "$mh" ] && [ -n "$SUDO" ]; then
            say "  MangoHud isn't installed yet; it will be installed too."
            NEED_PKGS+=("$mh")
        else
            warn "MangoHud isn't installed and can't be added from here. Install it from your software center."
        fi
    fi
else
    FPS=0
fi

# ------------------------------------------------------------------ root part (one password prompt)
pm_install() {
    case $PM in
        pacman)  $SUDO pacman -S --needed --noconfirm "$@" ;;
        apt-get) $SUDO apt-get install -y "$@" || { $SUDO apt-get update && $SUDO apt-get install -y "$@"; } ;;
        dnf)     $SUDO dnf install -y "$@" ;;
        zypper)  $SUDO zypper --non-interactive install "$@" ;;
    esac
}

fw_rules() {   # fw_rules add|remove ufw|firewalld[:zone]
    local net zone
    case $2 in
        ufw)
            for net in $PRIVATE_NETS; do
                if [ "$1" = add ]; then
                    $SUDO ufw allow from "$net" to any port $PORT proto tcp comment "PC Monitor (phone viewing)" >/dev/null
                else
                    $SUDO ufw delete allow from "$net" to any port $PORT proto tcp >/dev/null
                fi
            done ;;
        firewalld*)
            zone=${2#firewalld:}
            [ "$zone" = firewalld ] && zone=$($SUDO firewall-cmd --get-default-zone)
            for net in $PRIVATE_NETS; do
                $SUDO firewall-cmd -q --permanent --zone="$zone" --"$1"-rich-rule="rule family=ipv4 source address=$net port port=$PORT protocol=tcp accept" 2>/dev/null
            done
            $SUDO firewall-cmd -q --reload
            echo "firewalld:$zone" ;;
    esac
}

if [ ${#NEED_PKGS[@]} -gt 0 ] || [ ${#ROOT_JOBS[@]} -gt 0 ]; then
    step "System changes (your password may be asked for)"
    if [ ${#NEED_PKGS[@]} -gt 0 ]; then
        say "Installing: ${NEED_PKGS[*]}"
        if pm_install "${NEED_PKGS[@]}"; then ok "installed ${NEED_PKGS[*]}"
        else
            warn "Installing the packages didn't work."
            [ "$PM" = pacman ] && warn "Your package lists may be out of date: update the system (sudo pacman -Syu), then run this again."
        fi
    fi
    if [ -n "$FW_OLD" ] && { [ "$PHONE" = 0 ] || [ "${FW_OLD%%:*}" != "$FW" ]; }; then
        fw_rules remove "$FW_OLD" >/dev/null && ok "removed the old phone viewing firewall rule"
        FW_OLD=
    fi
    if [ "$PHONE" = 1 ] && [ -n "$FW" ] && [ -z "$FW_OLD" ] && [ -n "$SUDO" ]; then
        if rec=$(fw_rules add "$FW"); then
            FW_OLD=${rec:-$FW}
            ok "firewall: port $PORT open to your home network only"
        else
            warn "Could not add the firewall rule; your phone may not be able to connect."
        fi
    fi
fi

PY=$(find_python)
[ -n "$PY" ] || die "Python 3 is still missing."
if [ "$WINDOW" = 1 ] && ! have_window; then
    WINDOW=0
    warn "The window packages aren't available, so PC Monitor will open in your web browser."
fi

# ------------------------------------------------------------------ files
step "Installing PC Monitor"
# close a running copy so its files can be replaced (only ours, matched by path)
if pgrep -f "$DEST/(pc-monitor|app\.py|server\.py)" >/dev/null 2>&1; then
    pkill -f "$DEST/(pc-monitor|app\.py|server\.py)"
    sleep 1
    pkill -9 -f "$DEST/(pc-monitor|app\.py|server\.py)" 2>/dev/null
    ok "closed the running PC Monitor"
fi

mkdir -p "$(dirname "$DEST")" "$CONF" "$APPS" "$ICONS" || die "can't write to $HOME/.local"
rm -rf "$DEST.new"
cp -r "$SRC/app" "$DEST.new" || die "copying the files failed. Is the disk full?"
sed -i "1s|.*|#!$PY|" "$DEST.new/pc-monitor" 2>/dev/null   # this system's Python, not a venv's
chmod +x "$DEST.new/pc-monitor" "$DEST.new/uninstall.sh"
rm -rf "$DEST.old"
[ -d "$DEST" ] && mv "$DEST" "$DEST.old"
mv "$DEST.new" "$DEST" || die "could not move the files into $DEST"
rm -rf "$DEST.old"
ok "app files in $DEST"

cp "$SRC/pc-monitor.svg" "$ICONS/pc-monitor.svg"   # for the icon theme (taskbar, window)

desktop_entry() {   # desktop_entry [extra args for Exec]
    cat <<EOF
[Desktop Entry]
Type=Application
Name=PC Monitor
GenericName=Gaming System Monitor
Comment=Live CPU, GPU, FPS and temperature dashboard for gaming
Exec="$DEST/pc-monitor"$1
Icon=$DEST/pc-monitor.svg
Terminal=false
Categories=System;Monitor;
Keywords=fps;frametime;gpu;cpu;temperature;mangohud;dashboard;
StartupWMClass=$DESKTOP_ID
StartupNotify=true
Actions=browser;uninstall;

[Desktop Action browser]
Name=Open in web browser
Exec="$DEST/pc-monitor" --browser

[Desktop Action uninstall]
Name=Uninstall PC Monitor
Exec="$DEST/uninstall.sh"
EOF
}
desktop_entry "" > "$APPS/$DESKTOP_ID.desktop"
if [ "$WINDOW" = 0 ]; then   # browser mode: the main entry is the browser one
    sed -i 's|^Exec="\(.*\)/pc-monitor"$|Exec="\1/pc-monitor" --browser|; /^Actions=/s/browser;//' "$APPS/$DESKTOP_ID.desktop"
    sed -i '/^\[Desktop Action browser\]/,/^$/d' "$APPS/$DESKTOP_ID.desktop"
fi
ok "menu entry: PC Monitor (right-click it for Uninstall)"

mkdir -p "$HOME/.local/bin"
if [ ! -e "$HOME/.local/bin/pc-monitor" ] || [ -L "$HOME/.local/bin/pc-monitor" ]; then
    ln -sfn "$DEST/pc-monitor" "$HOME/.local/bin/pc-monitor"
fi

if [ "$LOGIN" = 1 ]; then
    mkdir -p "$AUTOSTART"
    {
        desktop_entry " --minimized" | sed '/^Actions=/,$d'
        echo "X-GNOME-Autostart-enabled=true"
    } > "$AUTOSTART/$DESKTOP_ID.desktop"
    ok "starts at login (minimized)"
else
    rm -f "$AUTOSTART/$DESKTOP_ID.desktop"
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$APPS" 2>/dev/null
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null
for k in kbuildsycoca6 kbuildsycoca5; do command -v $k >/dev/null 2>&1 && { $k >/dev/null 2>&1; break; }; done

# ------------------------------------------------------------------ settings
SETTINGS_ARGS=("phone_access=$([ "$PHONE" = 1 ] && echo true || echo false)")
if [ "$FPS" = 1 ]; then
    mango_out=$("$PY" "$SRC/setup_helper.py" mangohud) || mango_out=""
    if [ -n "$mango_out" ]; then
        mango_dir=$(printf '%s\n' "$mango_out" | tail -n1)
        printf '%s\n' "$mango_out" | sed '$d' | while read -r line; do warn "$line"; done
        if [ "$mango_dir" = "$HOME/.local/share/mangohud-logs" ]; then SETTINGS_ARGS+=("mango_dir=")
        else SETTINGS_ARGS+=("mango_dir=\"$mango_dir\""); fi
        if command -v mangohud >/dev/null 2>&1; then ok "MangoHud logs game FPS to $mango_dir"
        else ok "MangoHud's settings are ready, for when MangoHud is installed"; fi
    else
        warn "Could not set up MangoHud's config ($HOME/.config/MangoHud/MangoHud.conf)."
    fi
fi
"$PY" "$SRC/setup_helper.py" settings "${SETTINGS_ARGS[@]}" || warn "could not save $CONF/settings.json"

cat > "$STATE" <<EOF
# PC Monitor installer: your answers, used as the defaults next time
version=$VERSION
phone=$([ "$PHONE" = 1 ] && echo Y || echo N)
autostart=$([ "$LOGIN" = 1 ] && echo Y || echo N)
fps=$([ "$FPS" = 1 ] && echo Y || echo N)
firewall=$FW_OLD
window=$WINDOW
EOF

# ------------------------------------------------------------------ check
checks="import server, phone, app"
[ "$WINDOW" = 1 ] && checks="$checks, window"
if ! err=$(cd "$DEST" && PYTHONPATH="$DEST/lib" "$PY" -c "$checks" 2>&1); then
    say "$err"
    die "the installed app doesn't start (see the error above)."
fi
find "$DEST" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
ok "self-check passed"

# ------------------------------------------------------------------ done
step "Done: PC Monitor $VERSION is installed"
say "Open it from your app menu: ${B}PC Monitor${N} (in System), or run: pc-monitor"
[ "$WINDOW" = 0 ] && say "It opens in your web browser. Keep the tab open to keep its history and alerts."
[ "$PHONE" = 1 ] && say "On your phone: click the ${B}📱 Phone${N} button in PC Monitor and scan the code."
if [ "$FPS" = 1 ]; then
    say "For FPS, start games with MangoHud. In Steam: right-click a game, Properties,"
    say "and set Launch Options to:  ${B}mangohud %command%${N}"
    if command -v flatpak >/dev/null 2>&1 && flatpak info com.valvesoftware.Steam >/dev/null 2>&1; then
        warn "Your Steam is the Flatpak version. Its games may not be able to write logs PC Monitor can read."
    fi
fi
say "Uninstall: right-click PC Monitor in the menu, or run $DEST/uninstall.sh"
say "Read me: $DEST/README.txt"

if [ "$OPEN" = 1 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    say ""
    if ask "Open PC Monitor now?" Y; then
        if [ "$WINDOW" = 1 ]; then setsid -f "$DEST/pc-monitor" >/dev/null 2>&1
        else setsid -f "$DEST/pc-monitor" --browser >/dev/null 2>&1; fi
    fi
fi
exit 0
