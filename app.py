#!/usr/bin/env python3
"""PC Monitor desktop app: the dashboard in its own window (window.py, GTK + WebKit).

- Starts server.py if nothing is serving the dashboard yet, and stops it again
  when the window closes. If a server was already running (e.g. started with
  run.sh), it is left alone.
- Phone viewing (phone.py): the server listens on the home network unless
  ~/.config/pc-monitor/settings.json says {"phone_access": false}.
- Single instance: launching it again just brings the existing window forward.
- Browser mode: without GTK WebKit (e.g. on Bazzite or SteamOS, where system packages
  can't be added), it opens the dashboard in the web browser instead. The data service
  then runs in the background and quits 30 minutes after the last dashboard tab closes
  (never, when started at login with --minimized).
"""
import argparse
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import phone

HERE = Path(__file__).resolve().parent
BROWSER_IDLE_EXIT = 1800   # seconds


def server_up(url):
    try:
        with urllib.request.urlopen(url + "api/static", timeout=0.5) as r:
            return r.status == 200
    except OSError:
        return False


def start_server(port, idle_exit=0, detach=False):
    cmd = [sys.executable, str(HERE / "server.py"), "--port", str(port),
           "--host", "0.0.0.0" if phone.enabled() else "127.0.0.1"]   # phone view on/off
    if idle_exit:
        cmd += ["--idle-exit", str(idle_exit)]
    return subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=detach)


def open_browser(url):
    """Chrome-family default browser: an app window without tabs or address bar.
    Anything else: a normal tab in the default browser."""
    try:
        default = subprocess.run(["xdg-settings", "get", "default-web-browser"],
                                 capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        default = ""
    for desktop, cmds in (("chromium", ("chromium", "chromium-browser")),
                          ("google-chrome", ("google-chrome-stable", "google-chrome")),
                          ("brave", ("brave-browser", "brave")),
                          ("microsoft-edge", ("microsoft-edge-stable", "microsoft-edge")),
                          ("vivaldi", ("vivaldi-stable", "vivaldi"))):
        if default.startswith(desktop):
            for c in cmds:
                if shutil.which(c):
                    subprocess.Popen([c, f"--app={url}"], start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
    if shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", url], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        import webbrowser
        webbrowser.open(url)


def browser_mode(url, port, minimized):
    if not server_up(url):
        server = start_server(port, 0 if minimized else BROWSER_IDLE_EXIT, detach=True)
        for _ in range(75):   # up to 15 s
            time.sleep(0.2)
            if server_up(url) or server.poll() is not None:
                break
        if not server_up(url):
            msg = "PC Monitor could not start its data service. Run pc-monitor in a terminal to see the error."
            print(msg, file=sys.stderr)
            if shutil.which("notify-send"):
                subprocess.run(["notify-send", "-i", "pc-monitor", "PC Monitor", msg])
            return 1
    if not minimized:   # at login: just collect data and watch for alerts; open from the menu
        open_browser(url)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", help=argparse.SUPPRESS)   # self-test: save a PNG and exit
    ap.add_argument("--minimized", action="store_true", help="start minimized to the taskbar")
    ap.add_argument("--js", help=argparse.SUPPRESS)          # self-test: script to run before --snapshot
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--browser", action="store_true", help="open in the web browser, not a window")
    args = ap.parse_args()
    url = f"http://localhost:{args.port}/"
    window = None
    if not args.browser:
        try:
            import window
        except (ImportError, ValueError) as e:   # no PyGObject, or no WebKitGTK typelib
            print(f"No window support ({e}): opening the dashboard in the browser.", file=sys.stderr)
    if window:
        sys.exit(window.run(sys.argv[0], url, lambda: start_server(args.port), lambda: server_up(url),
                            args.snapshot, args.minimized, args.js))
    sys.exit(browser_mode(url, args.port, args.minimized))
