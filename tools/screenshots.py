#!/usr/bin/env python3
"""Screenshots of the dashboard in each theme, taken with WebKitGTK (the engine the app's
window uses), plus where every panel ended up, to check that a theme moved nothing.

    .venv/bin/python tools/demo_server.py &          # unchanging data
    python3 tools/screenshots.py OUT_DIR [theme ...] [--url http://localhost:8799/]
                                 [--size 1920x1080] [--boxes]

Without theme names it takes every theme in the page's picker. --boxes also writes
OUT_DIR/boxes.json: each theme's panel rectangles. Needs a desktop session (no window
is shown) and python3-gi with WebKit2 4.1 or 4.0.
"""
import argparse
import json
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:
    gi.require_version("WebKit2", "4.0")
from gi.repository import GLib, Gtk, WebKit2  # noqa: E402

BOXES_JS = """
const r = e => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height].map(Math.round); };
const out = {};
document.querySelectorAll('main .panel, main > section, .gauge-wrap').forEach((e, i) =>
  out[(e.id || e.className.replace(/\\s+/g, '.')) + '#' + i] = r(e));
// text that doesn't fit its box (ellipsis lines excluded): a theme's font may be too wide
const over = [];
document.querySelectorAll('header *, main *').forEach(e => {
  if (e.closest('svg') || e.tagName === 'CANVAS' || getComputedStyle(e).textOverflow === 'ellipsis') return;
  if (e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0 && getComputedStyle(e).overflowX !== 'visible')
    over.push((e.id || e.className || e.tagName) + ' ' + e.scrollWidth + '>' + e.clientWidth);
  const p = e.parentElement, b = e.getBoundingClientRect(), pb = p.getBoundingClientRect();
  if (p.closest('main') && b.right > pb.right + 1 && getComputedStyle(p).overflowX !== 'visible')
    over.push((e.id || e.className || e.tagName) + ' sticks out of ' + (p.id || p.className));
});
out._overflow = over;
return JSON.stringify(out);
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("themes", nargs="*")
    ap.add_argument("--url", default="http://localhost:8799/")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--boxes", action="store_true")
    ap.add_argument("--wait", type=float, default=2.5, help="seconds to let each theme settle")
    args = ap.parse_args()
    w, h = map(int, args.size.split("x"))
    args.out.mkdir(parents=True, exist_ok=True)

    win = Gtk.OffscreenWindow()
    win.set_default_size(w, h)
    view = WebKit2.WebView(web_context=WebKit2.WebContext.new_ephemeral())
    view.set_size_request(w, h)
    win.add(view)
    win.show_all()
    state = {"themes": list(args.themes), "boxes": {}, "i": 0}

    def js(code, then):
        view.call_async_javascript_function(code, -1, None, None, None, None,
            lambda v, res: then(v.call_async_javascript_function_finish(res).to_string()))

    def next_theme():
        if state["i"] >= len(state["themes"]):
            if args.boxes:
                (args.out / "boxes.json").write_text(json.dumps(state["boxes"], indent=1))
            Gtk.main_quit()
            return False
        t = state["themes"][state["i"]]
        view.load_uri(f"{args.url}?theme={t}")
        GLib.timeout_add(int(args.wait * 1000), shoot, t)
        return False

    def shoot(t):
        def saved(v, res):
            v.get_snapshot_finish(res).write_to_png(str(args.out / f"{t}.png"))
            print("saved", args.out / f"{t}.png", flush=True)
            if args.boxes:
                def got(s):
                    state["boxes"][t] = json.loads(s)
                    for o in state["boxes"][t]["_overflow"]:
                        print(f"  {t}: overflow: {o}", flush=True)
                    advance()
                js(BOXES_JS, got)
            else:
                advance()
        view.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, saved)
        return False

    def advance():
        state["i"] += 1
        GLib.idle_add(next_theme)

    def start(*_):
        if state["themes"]:
            return next_theme()
        view.load_uri(args.url)

        def got(s):
            state["themes"] = json.loads(s)
            next_theme()
        GLib.timeout_add(1500, lambda: js(
            "return JSON.stringify([...document.querySelectorAll('#theme-select option')].map(o => o.value));",
            got) and False)
        return False

    GLib.idle_add(start)
    GLib.timeout_add_seconds(600, lambda: sys.exit("timed out"))
    Gtk.main()


if __name__ == "__main__":
    main()
