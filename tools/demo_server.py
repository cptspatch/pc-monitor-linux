#!/usr/bin/env python3
"""The dashboard page with made-up, unchanging data: for screenshots and for checking
that themes don't move anything. Serves the real page, art and fonts through server.py's
handler; only the /api/ answers are canned (a game running, an hour of history).

    .venv/bin/python tools/demo_server.py [--port 8799] [--alert]

The values never change while it runs, so two screenshots of one theme are identical.
"""
import argparse
import json
import math
import random
import sys
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

NOW = 1797800400.5          # a fixed moment, so the charts' time labels never change
GAME_FROM = NOW - 1500      # the game started 25 minutes ago
THREADS = 16


def row(t, rnd):
    g = t >= GAME_FROM
    k = min(1, (t - GAME_FROM) / 300) if g else 0   # warm-up over 5 minutes
    wob = math.sin(t / 37) * 0.5 + math.sin(t / 11) * 0.3
    fps = 141 + 9 * wob + rnd.uniform(-4, 4) if g else None
    return {
        "t": t,
        "cpu_util": round((34 if g else 4) + 6 * wob + rnd.uniform(-2, 2), 1),
        "cpu_max_core": round((78 if g else 12) + 10 * wob + rnd.uniform(-4, 4), 1),
        "cpu_temp": round(44 + 24 * k + 2 * wob + rnd.uniform(-.5, .5), 1),
        "cpu_freq_max": round(4800 + rnd.uniform(-60, 40)) if g else 4200,
        "gpu_util": round((93 if g else 3) + 4 * wob + rnd.uniform(-2, 2)) if g else 3,
        "gpu_temp": round(38 + 31 * k + 1.5 * wob),
        "gpu_hotspot": None,
        "gpu_vram": round(1.4 + 6.1 * k + 0.2 * wob, 2),
        "gpu_power": round(28 + 228 * k + 12 * wob + rnd.uniform(-5, 5), 1),
        "gpu_clock": round(2610 + 40 * wob) if g else 210,
        "gpu_throttle": 1 if g and k == 1 and math.sin(t / 53) > .8 else 0,
        "ram_used": round(9.2 + 6.3 * k + 0.1 * wob, 2),
        "fps": round(fps, 1) if g else None,
        "ft_avg": round(1000 / fps, 2) if g else None,
        "ft_max": round(1000 / fps * (1.35 + rnd.random() * .35 + (rnd.random() < .03) * rnd.uniform(.8, 2.2)), 2) if g else None,
    }


def build(alert):
    rnd = random.Random(7)
    fine = [row(NOW - 3599 + i, rnd) for i in range(3600)]
    coarse = [dict(fine[i], t=fine[i]["t"]) for i in range(9, 3600, 10)]
    last = fine[-1]
    per_core = [round(min(100, max(1, 38 + 30 * math.sin(i * 1.7) + rnd.uniform(-8, 8))), 1) for i in range(THREADS)]
    per_core[5] = 91.0
    static = {
        "cpu_model": "AMD Ryzen 7 7800X3D 8-Core Processor", "cpu_temp_label": "Tctl",
        "cores_logical": THREADS, "ram_total_gb": 31.2,
        "gpu": {"name": "NVIDIA GeForce RTX 4070 SUPER", "vendor": "nvidia", "integrated": False,
                "vram_total_gb": 12.0, "has_hotspot": False, "has_throttle": True},
        "limits": {"cpu_temp": [80, 87], "gpu_temp": [78, 83], "hotspot": None, "hotspot_crit": None},
        "platform": "demo", "has_cpu_power": False, "swap_label": "Swap/zram",
        "started": time.time() - 3 * 3600, "interval": 1.0, "coarse_every": 10,
        "version": server.APP_VERSION if hasattr(server, "APP_VERSION") else None,
    }
    active = [{"level": "warning", "msg": "GPU temperature 79 °C"}] if alert else []
    log = [{"t": NOW - 900, "level": "warning", "msg": "VRAM 91% used", "seq": 1},
           {"t": NOW - 840, "level": "cleared", "msg": "VRAM back to normal", "seq": 2}]
    sample = {
        "t": NOW,
        "cpu": {"util": last["cpu_util"], "max_core": 91.0, "per_core": per_core,
                "freq": [4800 - 37 * (i % 5) for i in range(THREADS)], "temp": last["cpu_temp"],
                "temps": {"Tctl": last["cpu_temp"], "Tccd1": round(last["cpu_temp"] - 4, 1)},
                "governor": "performance", "load1": 4.12},
        "mem": {"used_gb": last["ram_used"], "percent": round(last["ram_used"] / 31.2 * 100, 1), "swap_used_gb": 0.0},
        "gpu": {"util": last["gpu_util"], "mem_util": 41, "temp": last["gpu_temp"], "hotspot": None,
                "vram_used_gb": last["gpu_vram"], "clock_core": last["gpu_clock"], "clock_mem": 10501,
                "power_w": last["gpu_power"], "power_limit_w": 285, "fan": 54, "pstate": 0,
                "throttle": [], "asleep": False},
        "game": {"active": True, "game": "Skyforge", "fps": last["fps"], "low1_fps": 98.4, "low01_fps": 81.2},
        "self": {"cpu": 0.9, "rss_mb": 54.8},
        "alerts": {"active": active, "log": log, "seq": 2},
        "row": last,
    }
    return static, fine, coarse, sample


class Demo(server.Handler):
    data = None

    def do_GET(self):
        path, _, qs = self.path.partition("?")
        static, fine, coarse, sample = self.data
        if path == "/api/static":
            self._send(200, json.dumps(static), "application/json")
        elif path == "/api/history":
            self._send(200, json.dumps(coarse if "res=coarse" in qs else fine), "application/json")
        elif path == "/api/phone":
            self._send(200, json.dumps({"enabled": False, "reason": "demo", "urls": []}), "application/json")
        elif path == "/api/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            msg = f"data: {json.dumps(sample)}\n\n".encode()
            try:
                while True:   # the same sample every second: nothing ever moves
                    self.wfile.write(msg)
                    self.wfile.flush()
                    time.sleep(1)
            except OSError:
                pass
            self.close_connection = True
        else:
            super().do_GET()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--alert", action="store_true", help="show a warning alert")
    args = ap.parse_args()
    Demo.data = build(args.alert)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Demo)
    srv.daemon_threads = True
    print(f"demo dashboard on http://localhost:{args.port}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
