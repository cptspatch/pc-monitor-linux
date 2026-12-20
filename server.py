#!/usr/bin/env python3
"""Lightweight gaming PC monitor: samples CPU/GPU/RAM once a second and serves
a live dashboard page. Standard library HTTP server + psutil; GPU data from NVML
(NVIDIA) or the amdgpu driver (AMD Radeon), see gpus.py.
Game FPS/frametimes come from MangoHud's CSV logs (see mango.py).

Usage:  .venv/bin/python server.py [--port 8765] [--host 127.0.0.1]
"""
import argparse
import glob
import json
import os
import queue
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psutil

import gpus
import limits
import phone
import settings
from alerts import Alerts
from mango import MangoTail, folder_size_mb, prune_logs


HERE = Path(__file__).resolve().parent
INTERVAL = 1.0            # seconds between samples
FINE_LEN = 3600           # 1 h of 1 s samples
COARSE_EVERY = 10         # aggregate every 10 fine samples
COARSE_LEN = 8640         # 24 h of 10 s samples
MANGO_DIR = Path(settings.load().get("mango_dir") or Path.home() / ".local/share/mangohud-logs").expanduser()
# The app's version: the VERSION file is the one place it is set (build.sh reads it too)
try:
    APP_VERSION = (HERE / "VERSION").read_text().strip() or None
except OSError:
    APP_VERSION = None
# Files the page loads by name: theme art (static/themes/) and theme fonts (static/fonts/)
ASSET_TYPES = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".svg": "image/svg+xml",
               ".woff2": "font/woff2"}


# ---------------------------------------------------------------- sensors
def find_hwmon(name):
    for d in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            if Path(d, "name").read_text().strip() == name:
                return Path(d)
        except OSError:
            pass
    return None


def read_int(path):
    try:
        return int(Path(path).read_text())
    except (OSError, ValueError):
        return None


class CpuTemps:
    """AMD Ryzen: k10temp (or zenpower): Tctl, the control temp, and Tccd* per chiplet.
    Intel: coretemp: "Package id 0" and "Core N"."""
    DRIVERS = (("k10temp", "Tctl"), ("zenpower", "Tctl"), ("coretemp", "Package id 0"))

    def __init__(self):
        self.files = {}
        self.main = None      # the label shown as "CPU temperature"
        self.driver = None
        self.crit = None      # Intel: the temperature where the CPU throttles (TjMax)
        for driver, main in self.DRIVERS:
            hw = find_hwmon(driver)
            if not hw:
                continue
            for lbl in sorted(hw.glob("temp*_label")):
                name = lbl.read_text().strip()
                self.files[name] = hw / lbl.name.replace("_label", "_input")
                if name == main:
                    crit = read_int(hw / lbl.name.replace("_label", "_crit"))
                    self.crit = crit / 1000 if crit else None
            if self.files:
                self.driver = driver
                self.main = main if main in self.files else next(iter(self.files))
                break

    def read(self):
        out = {}
        for name, f in self.files.items():
            v = read_int(f)
            if v is not None:
                out[name] = v / 1000
        return out


def limits_for(model, temps, gpu):
    """This PC's alert temperatures (see limits.py, shared with the Windows edition)."""
    crit = None
    if gpu is not None and gpu.vendor == "amd" and gpu.temp_junction:
        c = read_int(str(gpu.temp_junction).replace("_input", "_crit"))
        crit = c / 1000 if c else None
    return limits.limits_for(model, temps.crit, gpu.vendor if gpu else None,
                             bool(gpu and gpu.integrated), bool(gpu and gpu.static["has_hotspot"]), crit)


# ---------------------------------------------------------------- sampler
class Sampler(threading.Thread):
    def __init__(self, mango_dir=MANGO_DIR, keep_days=2, idle_exit=0):
        super().__init__(daemon=True)
        self.idle_exit = idle_exit   # seconds with no page open before the server quits (0 = never)
        self.mango_dir = mango_dir
        self.keep_days = keep_days
        self.mango = MangoTail(mango_dir)
        self.mango_dir_mb = folder_size_mb(mango_dir)
        self.cpu_temps = CpuTemps()
        self.gpu = gpus.pick(settings.load().get("gpu", "auto"))
        gpu_static = self.gpu.static if self.gpu else {}
        cpu_model = self._cpu_model()
        self.limits = limits_for(cpu_model, self.cpu_temps, self.gpu)
        self.alerts = Alerts(gpu_static.get("vram_total_gb"), self.limits)
        self.me = psutil.Process()
        self.fine = deque(maxlen=FINE_LEN)
        self.coarse = deque(maxlen=COARSE_LEN)
        self._bucket = []
        self.latest = None
        self.lock = threading.Lock()
        self.subscribers = set()
        self._error_logged = False
        self.static = {
            "cpu_model": cpu_model,
            "cpu_temp_label": {"Tctl": "Tctl", "Package id 0": "Package"}.get(self.cpu_temps.main,
                                                                               self.cpu_temps.main),
            "cores_logical": psutil.cpu_count(),
            "ram_total_gb": round(psutil.virtual_memory().total / 2**30, 1),
            "gpu": gpu_static,
            "limits": self.limits,
            "platform": "linux",
            "version": APP_VERSION,
            "has_cpu_power": False,     # RAPL is root-only on Linux (the Windows edition has it)
            "swap_label": "Swap/zram",
            "started": time.time(),
            "interval": INTERVAL,
            "coarse_every": COARSE_EVERY,
            "mango_dir": str(mango_dir),
            "mango_keep_days": keep_days,
        }
        psutil.cpu_percent(percpu=True)   # prime the counters
        self.me.cpu_percent()

    @staticmethod
    def _cpu_model():
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
        return "CPU"

    @staticmethod
    def _governor():
        try:
            return Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read_text().strip()
        except OSError:
            return None

    def sample(self):
        per_core = psutil.cpu_percent(percpu=True)
        freqs = psutil.cpu_freq(percpu=True) or []
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        temps = self.cpu_temps.read()
        with self.me.oneshot():
            own_cpu = self.me.cpu_percent()
            own_rss = self.me.memory_info().rss
        s = {
            "t": round(time.time(), 1),
            "cpu": {
                "util": round(sum(per_core) / len(per_core), 1),
                "max_core": max(per_core),
                "per_core": per_core,
                "freq": [round(f.current) for f in freqs],
                "temp": temps.get(self.cpu_temps.main),
                "temps": temps,
                "governor": self._governor(),
                "load1": round(os.getloadavg()[0], 2),
            },
            "mem": {
                "used_gb": round((vm.total - vm.available) / 2**30, 2),
                "percent": vm.percent,
                "swap_used_gb": round(sw.used / 2**30, 2),
            },
            "gpu": self.gpu.read() if self.gpu else {},
            "game": {**self.mango.poll(), "log_dir_mb": self.mango_dir_mb},
            "self": {"cpu": round(own_cpu, 2), "rss_mb": round(own_rss / 2**20, 1)},
        }
        s["alerts"] = self.alerts.update(s)
        return s

    @staticmethod
    def slim(s):
        """History rows: drop per-core arrays to keep history small."""
        c = s["cpu"]
        g = s["gpu"]
        return {
            "t": s["t"],
            "cpu_util": c["util"], "cpu_max_core": c["max_core"], "cpu_temp": c["temp"],
            "cpu_freq_max": max(c["freq"]) if c["freq"] else None,
            "gpu_util": g.get("util"), "gpu_temp": g.get("temp"), "gpu_hotspot": g.get("hotspot"),
            "gpu_vram": g.get("vram_used_gb"), "gpu_power": g.get("power_w"),
            "gpu_clock": g.get("clock_core"),
            "gpu_throttle": 1 if any(r in ("Power limit", "Thermal (SW)", "Thermal (HW)",
                                          "HW slowdown", "Power brake")
                                     for r in g.get("throttle") or []) else 0,
            "ram_used": s["mem"]["used_gb"],
            "fps": s["game"].get("fps"),
            "ft_avg": s["game"].get("ft_avg"),
            "ft_max": s["game"].get("ft_max"),
        }

    def _aggregate(self, rows):
        out = {"t": rows[-1]["t"]}
        for k in rows[0]:
            if k == "t":
                continue
            vals = [r[k] for r in rows if r[k] is not None]
            if not vals:
                out[k] = None
            elif k in ("cpu_temp", "gpu_temp", "gpu_hotspot", "cpu_max_core", "gpu_throttle", "ft_max"):
                out[k] = max(vals)        # keep peaks visible when zoomed out
            else:
                out[k] = round(sum(vals) / len(vals), 2)
        return out

    def housekeeping(self):
        prune_logs(self.mango_dir, self.keep_days)
        self.mango_dir_mb = folder_size_mb(self.mango_dir)

    def run(self):
        next_t = time.monotonic()
        last_house = 0
        last_viewer = next_t
        while True:
            if time.monotonic() - last_house > 600:   # every 10 min
                self.housekeeping()
                last_house = time.monotonic()
            try:
                s = self.sample()
                row = self.slim(s)
            except Exception:   # an odd sensor must not stop the dashboard: skip this second
                if not self._error_logged:
                    import traceback
                    traceback.print_exc()
                    self._error_logged = True
                next_t += INTERVAL
                time.sleep(max(0, next_t - time.monotonic()))
                continue
            with self.lock:
                self.latest = s
                self.fine.append(row)
                self._bucket.append(row)
                if len(self._bucket) >= COARSE_EVERY:
                    self.coarse.append(self._aggregate(self._bucket))
                    self._bucket = []
                subs = list(self.subscribers)
            if subs:
                last_viewer = time.monotonic()
            elif self.idle_exit and time.monotonic() - last_viewer > self.idle_exit:
                os._exit(0)   # browser mode: every dashboard tab has been closed for a while
            s["row"] = row
            msg = json.dumps(s, separators=(",", ":"))
            for q in subs:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    pass
            next_t += INTERVAL
            time.sleep(max(0, next_t - time.monotonic()))


# ---------------------------------------------------------------- http
class Handler(BaseHTTPRequestHandler):
    sampler: Sampler = None
    bound = ("127.0.0.1", 8765)   # (host, port) the server listens on, set by main()
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # keep the terminal quiet
        pass

    def _send(self, code, body, ctype):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, qs = self.path.partition("?")
        s = self.sampler
        if path in ("/", "/index.html"):
            self._send(200, (HERE / "static" / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
        elif path == "/api/static":
            self._send(200, json.dumps(s.static), "application/json")
        elif path == "/api/history":
            coarse = "res=coarse" in qs
            with s.lock:
                rows = list(s.coarse if coarse else s.fine)
            self._send(200, json.dumps(rows, separators=(",", ":")), "application/json")
        elif path == "/api/phone":   # address + QR code for the Phone button
            self._send(200, json.dumps(phone.info(*self.bound)), "application/json")
        elif path == "/api/stream":
            self._stream()
        elif path == "/companion":   # optional picture for the status panel
            for ext, ctype in ((".png", "image/png"), (".webp", "image/webp"),
                               (".jpg", "image/jpeg"), (".jpeg", "image/jpeg")):
                f = HERE / "static" / ("companion" + ext)
                if f.is_file():
                    self._send(200, f.read_bytes(), ctype)
                    break
            else:
                self._send(404, "no companion image", "text/plain")
        elif path.startswith(("/themes/", "/fonts/")):
            self._asset(path)
        else:
            self._send(404, "not found", "text/plain")

    def _asset(self, path):
        """A theme's art or font: one plain file name in static/themes or static/fonts."""
        folder, _, name = path[1:].partition("/")
        ctype = ASSET_TYPES.get(Path(name).suffix.lower())
        f = HERE / "static" / folder / name
        if ctype and re.fullmatch(r"[A-Za-z0-9_-]+\.[a-z0-9]+", name) and f.is_file():
            self._send(200, f.read_bytes(), ctype)
        else:
            self._send(404, "not found", "text/plain")

    def _stream(self):
        q = queue.Queue(maxsize=5)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        with self.sampler.lock:
            self.sampler.subscribers.add(q)
            latest = self.sampler.latest
        try:
            if latest:
                self.wfile.write(f"data: {json.dumps(latest)}\n\n".encode())
                self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(f"data: {msg}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with self.sampler.lock:
                self.sampler.subscribers.discard(q)
            self.close_connection = True


def main():
    ap = argparse.ArgumentParser(description="Gaming PC monitor")
    ap.add_argument("--host", default="127.0.0.1",
                    help="use 0.0.0.0 to view from a phone or other devices on your Wi-Fi")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--mango-dir", type=Path, default=MANGO_DIR,
                    help="MangoHud output_folder to read game logs from")
    ap.add_argument("--keep-days", type=float, default=2,
                    help="delete MangoHud logs older than this (0 = keep forever)")
    ap.add_argument("--idle-exit", type=float, default=0, metavar="SECONDS",
                    help="quit after no dashboard page has been open this long (0 = never)")
    args = ap.parse_args()

    try:
        os.nice(10)   # the game always wins CPU contention
    except OSError:
        pass

    sampler = Sampler(args.mango_dir, args.keep_days, args.idle_exit)
    sampler.start()
    Handler.sampler = sampler
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True
    Handler.bound = (args.host, srv.server_address[1])
    print(f"PC dashboard on http://{'localhost' if args.host == '127.0.0.1' else args.host}:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
