"""Small jobs for install.sh that are easier in Python than in shell.

  setup_helper.py settings KEY=JSON ...   merge keys into ~/.config/pc-monitor/settings.json
  setup_helper.py mangohud                set up MangoHud's CSV logging for PC Monitor;
                                          prints notes for the user, and the log folder
                                          on the last line
"""
import json
import os
import sys
from pathlib import Path

HOME = Path.home()
SETTINGS = HOME / ".config/pc-monitor/settings.json"
MANGO_CONF = HOME / ".config/MangoHud/MangoHud.conf"
DEFAULT_LOGS = HOME / ".local/share/mangohud-logs"
MARK = "# added by the PC Monitor installer"


def settings(pairs):
    try:
        data = json.loads(SETTINGS.read_text())
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    for p in pairs:
        key, _, value = p.partition("=")
        if value == "":
            data.pop(key, None)
        else:
            data[key] = json.loads(value)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, SETTINGS)


def _value(line):
    return line.split("=", 1)[1].strip() if "=" in line else ""


def mangohud():
    """PC Monitor reads MangoHud's per-frame CSV logs. That needs output_folder and
    autostart_log=1, and no log_interval/log_duration (they thin out or cut the log).
    The user's other MangoHud settings are kept; a backup is made before the first change."""
    notes = []
    lines = MANGO_CONF.read_text().splitlines() if MANGO_CONF.is_file() else []
    out, folder, changed, autostart_ok = [], None, False, False
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if line.lstrip().startswith("#") or not key:
            out.append(line)
        elif key == "output_folder" and _value(line):
            folder = Path(os.path.expanduser(_value(line)))
            out.append(line)
        elif key == "autostart_log" and _value(line) not in ("0", ""):
            autostart_ok = True
            out.append(line)
        elif key in ("autostart_log", "log_interval", "log_duration"):
            out.append(f"# {line.strip()}   {MARK}: PC Monitor needs every frame logged")
            changed = True
        else:
            if key == "no_display":
                notes.append("Your MangoHud config hides the overlay (no_display), which also "
                             "stops its logging. Remove that line to get FPS in PC Monitor.")
            out.append(line)
    added = []
    if folder is None:
        folder = DEFAULT_LOGS
        added.append(f"output_folder={folder}")
    if not autostart_ok:
        added.append("autostart_log=1")
    if added:
        out += ["", MARK + " (game FPS and frametimes):"] + added
        changed = True
    if changed:
        MANGO_CONF.parent.mkdir(parents=True, exist_ok=True)
        backup = MANGO_CONF.with_name("MangoHud.conf.before-pc-monitor")
        if MANGO_CONF.is_file() and not backup.exists():
            backup.write_bytes(MANGO_CONF.read_bytes())
            notes.append(f"Your old MangoHud settings were saved as {backup}")
        MANGO_CONF.write_text("\n".join(out).lstrip("\n") + "\n")
    folder.mkdir(parents=True, exist_ok=True)
    for n in notes:
        print(n)
    print(folder)


if __name__ == "__main__":
    if sys.argv[1] == "settings":
        settings(sys.argv[2:])
    elif sys.argv[1] == "mangohud":
        mangohud()
    else:
        sys.exit(f"unknown command {sys.argv[1]}")
