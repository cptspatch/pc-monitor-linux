#!/bin/sh
# PC Monitor for Linux @VERSION@: installer.
#
#   Run it from a terminal:   sh PC-Monitor-Linux-Setup.run
#
# This is a shell script with the app attached after it as a .tar.gz archive.
# It unpacks into a temporary folder and runs install.sh from there; nothing
# needs root except the optional system packages and firewall rule, which ask first.
PAYLOAD_LINE=@PAYLOAD_LINE@
PAYLOAD_SHA256=@PAYLOAD_SHA256@

# Opened by double-click (no terminal): reopen in a terminal so the questions can be answered.
args="$*"   # only simple options (--yes, --no-open), so this is safe to split again
case " $args " in *" --yes "*|*" -y "*) PCM_IN_TERMINAL=no ;; esac   # nothing to ask
if [ ! -t 0 ] && [ ! -t 1 ] && [ -z "${PCM_IN_TERMINAL:-}" ]; then
    export PCM_IN_TERMINAL=1
    self=$(readlink -f "$0")
    for t in "konsole -e" "gnome-terminal --" "kgx --" "ptyxis --" "xfce4-terminal -x" \
             "mate-terminal -x" "lxterminal -e" "tilix -e" "alacritty -e" "kitty" \
             "wezterm start --" "foot" "xterm -e" "x-terminal-emulator -e"; do
        set -- $t
        # shellcheck disable=SC2086
        if command -v "$1" >/dev/null 2>&1; then exec "$@" sh "$self" $args; fi
    done
    command -v notify-send >/dev/null 2>&1 &&
        notify-send "PC Monitor" "Open a terminal and run:  sh '$self'"
    exit 1
fi

tmp=$(mktemp -d "${TMPDIR:-/tmp}/pc-monitor-setup.XXXXXX") || exit 1
trap 'rm -rf "$tmp"' EXIT
trap 'exit 130' INT TERM
tail -n +"$PAYLOAD_LINE" "$0" > "$tmp/payload.tar.gz"
if command -v sha256sum >/dev/null 2>&1 &&
   ! echo "$PAYLOAD_SHA256  $tmp/payload.tar.gz" | sha256sum -c --status; then
    echo "This installer file is damaged (the download was probably cut short)."
    echo "Please download it again."
    rc=1
elif ! tar -xzf "$tmp/payload.tar.gz" -C "$tmp"; then
    echo "Could not unpack the installer. Is the disk full?"
    rc=1
else
    bash "$tmp/pc-monitor-setup/install.sh" "$@"
    rc=$?
fi
if [ "${PCM_IN_TERMINAL:-}" = 1 ]; then
    printf '\nPress Enter to close this window. '
    read -r _ || true
fi
exit $rc
# ---- the app archive follows; nothing below this line is shell script ----
