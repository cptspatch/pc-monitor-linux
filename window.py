"""PC Monitor's own window: GTK 3 + WebKitGTK around the dashboard page.

Imported by app.py only when those system libraries are installed; importing this
module raises ImportError or ValueError when they aren't.
"""
import os
import signal
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")   # else the newest Gdk (4) may load, which clashes with Gtk 3
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:   # older distros only have the libsoup2 build; the API we use is the same
    gi.require_version("WebKit2", "4.0")
from gi.repository import Gdk, GLib, Gtk, WebKit2  # noqa: E402

try:   # newer PyGObject moved unix signal handling to GLibUnix
    gi.require_version("GLibUnix", "2.0")
    from gi.repository import GLibUnix  # noqa: E402
    _signal_add = GLibUnix.signal_add
except (ValueError, ImportError, AttributeError):
    _signal_add = GLib.unix_signal_add

APP_ID = os.environ.get("PCM_APP_ID", "local.PCMonitor")   # tests use another, to run next to a real one
HERE = Path(__file__).resolve().parent


class App(Gtk.Application):
    def __init__(self, url, start_server, server_up, snapshot=None, minimized=False, js=None):
        super().__init__(application_id=APP_ID)
        self.url = url
        self.start_server = start_server   # () -> Popen, when nothing serves the dashboard yet
        self.server_up = server_up
        self.js = js
        self.minimized = minimized
        self.win = None
        self.server = None
        self.snapshot = snapshot
        self.waited = 0

    def do_startup(self):
        Gtk.Application.do_startup(self)
        # logout / kill: close cleanly so the data service is stopped too
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            _signal_add(GLib.PRIORITY_DEFAULT, sig, self._on_signal)

    def _on_signal(self):
        self.quit()
        return False

    def do_activate(self):
        if self.win:
            self.win.present()
            return
        if not self.server_up():
            self.server = self.start_server()

        self.win = Gtk.ApplicationWindow(application=self, title="PC Monitor")
        self.win.set_default_size(1600, 1000)
        svg = next((p for p in (HERE / "pc-monitor.svg", HERE / "packaging/pc-monitor.svg") if p.is_file()), None)
        try:   # the file itself: a newly installed theme icon may not be picked up until next login
            self.win.set_icon_from_file(str(svg))
        except (TypeError, GLib.Error):
            self.win.set_icon_name("utilities-system-monitor")
        settings = WebKit2.Settings(enable_developer_extras=False,
                                    enable_back_forward_navigation_gestures=False,
                                    media_playback_requires_user_gesture=False)   # alert sounds
        self.view = WebKit2.WebView(settings=settings)
        self.view.set_background_color(_rgba("#07111b"))
        self.win.add(self.view)
        self.win.connect("destroy", lambda *_: self.quit())
        self.win.show_all()
        if self.minimized:
            self.win.iconify()   # e.g. at login: collect data and alert, open it when wanted
        GLib.timeout_add(200, self._load_when_ready)

    def _load_when_ready(self):
        if self.server_up():
            self.view.load_uri(self.url)
            if self.snapshot:
                if self.js:   # self-test: run a script (e.g. switch theme) before the snapshot
                    GLib.timeout_add_seconds(3, lambda: self.view.evaluate_javascript(
                        self.js, -1, None, None, None, None) and False)
                GLib.timeout_add_seconds(5, self._take_snapshot)
            return False
        self.waited += 200
        if self.waited > 15000 or (self.server and self.server.poll() is not None):
            self.view.load_html("<body style='background:#07111b;color:#efefef;font:16px system-ui;padding:40px'>"
                                "<h2>PC Monitor could not start its data service</h2>"
                                "<p>Run <code>pc-monitor</code> in a terminal to see the error.</p></body>", None)
            return False
        return True

    def _take_snapshot(self):
        def audio(view, res):
            try:
                print("audio:", view.call_async_javascript_function_finish(res).to_string(), flush=True)
            except GLib.Error as e:
                print("audio check failed:", e.message, flush=True)
        self.view.call_async_javascript_function(
            "const a = new AudioContext(); const before = a.state;"
            "await Promise.race([a.resume(), new Promise(r => setTimeout(r, 1500))]);"
            "return before + ' -> ' + a.state;", -1, None, None, None, None, audio)

        def done(view, res):
            view.get_snapshot_finish(res).write_to_png(self.snapshot)
            GLib.timeout_add_seconds(3, self.quit)
        self.view.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, done)
        return False

    def do_shutdown(self):
        if self.server and self.server.poll() is None:
            self.server.terminate()
            try:
                self.server.wait(timeout=3)
            except Exception:   # subprocess.TimeoutExpired
                self.server.kill()
        Gtk.Application.do_shutdown(self)


def _rgba(hexcolor):
    c = Gdk.RGBA()
    c.parse(hexcolor)
    return c


def run(argv0, url, start_server, server_up, snapshot=None, minimized=False, js=None):
    GLib.set_prgname(APP_ID)
    GLib.set_application_name("PC Monitor")
    return App(url, start_server, server_up, snapshot, minimized, js).run([argv0])
