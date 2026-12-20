#!/usr/bin/env python3
"""Checks a running PC Monitor data service against API.md: the fields the shared
dashboard page needs. Works with either edition. Standard library only.

    python3 tools/check_api.py [http://localhost:8765]

Exit status 1 if a required field is missing or has the wrong type.
"""
import json
import sys
import urllib.request

NUM = (int, float)
OPT = "optional"   # marker: may be absent
N = type(None)

STATIC = {
    "cpu_model": str, "cpu_temp_label": str, "ram_total_gb": NUM, "started": NUM,
    "interval": NUM, "coarse_every": NUM, "gpu": dict, "limits": dict, "has_cpu_power": bool,
    "swap_label": (str, OPT), "elevated": (bool, OPT), "elevated_hint": (str, OPT),
    "platform": (str, OPT), "version": (str, N, OPT),
}
GPU_STATIC = {
    "name": str, "vendor": str, "integrated": bool, "vram_total_gb": NUM,
    "has_hotspot": bool, "has_throttle": bool, "power_is_chip": (bool, OPT),
}
LIMITS = {"cpu_temp": list, "gpu_temp": list, "hotspot": (list, N), "hotspot_crit": (*NUM, N)}
SAMPLE = {"t": NUM, "cpu": dict, "mem": dict, "gpu": dict, "game": dict, "self": dict,
          "alerts": dict, "row": dict}
CPU = {"util": NUM, "max_core": NUM, "per_core": list, "freq": list, "temp": (*NUM, N),
       "temps": dict, "governor": (str, N, OPT), "load1": (*NUM, N, OPT), "power_w": (*NUM, N, OPT)}
MEM = {"used_gb": NUM, "percent": NUM, "swap_used_gb": NUM}
GPU = {k: (*NUM, N) for k in ("util", "mem_util", "temp", "hotspot", "vram_used_gb", "clock_core",
                              "clock_mem", "power_w", "power_limit_w", "fan", "pstate")}
GPU.update({"throttle": (list, N), "asleep": (bool, OPT)})
GAME = {"active": bool, "last_game": (dict, N, OPT), "capture": (str, OPT)}
SELF = {"cpu": NUM, "rss_mb": NUM}
ALERTS = {"active": list, "log": list, "seq": NUM}
ROW = {k: (*NUM, N) for k in ("cpu_util", "cpu_max_core", "cpu_temp", "cpu_freq_max", "gpu_util",
                              "gpu_temp", "gpu_hotspot", "gpu_vram", "gpu_power", "gpu_clock",
                              "gpu_throttle", "ram_used", "fps", "ft_avg", "ft_max")}
ROW.update({"t": NUM, "cpu_power": (*NUM, N, OPT)})
PHONE = {"enabled": bool, "reason": str}

problems = []


def check(where, obj, spec):
    if not isinstance(obj, dict):
        problems.append(f"{where}: expected an object, got {type(obj).__name__}")
        return
    for key, want in spec.items():
        types = want if isinstance(want, tuple) else (want,)
        optional = OPT in types
        types = tuple(t for t in types if t is not OPT)
        if key not in obj:
            if not optional:
                problems.append(f"{where}.{key}: missing")
            continue
        v = obj[key]
        if isinstance(v, bool) and bool not in types:   # bool is an int in Python
            problems.append(f"{where}.{key}: is a bool, expected {', '.join(t.__name__ for t in types)}")
        elif not isinstance(v, types):
            problems.append(f"{where}.{key}: is {type(v).__name__} ({v!r:.40}), "
                            f"expected {', '.join(t.__name__ for t in types)}")


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return json.load(r)


def asset(base, path, ctype):
    """Theme art and fonts: the page loads them by name from static/themes and static/fonts."""
    try:
        with urllib.request.urlopen(base + path, timeout=10) as r:
            if not r.headers.get("Content-Type", "").startswith(ctype):
                problems.append(f"{path}: served as {r.headers.get('Content-Type')}, expected {ctype}")
    except OSError as e:
        problems.append(f"{path}: not served ({e}); copy static/themes and static/fonts, serve /themes/ and /fonts/")


def one_sample(base):
    with urllib.request.urlopen(base + "/api/stream", timeout=10) as r:
        for line in r:
            if line.startswith(b"data: "):
                return json.loads(line[6:])
    raise RuntimeError("the stream ended without a sample")


def main():
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765").rstrip("/")
    static = get(base, "/api/static")
    check("static", static, STATIC)
    if static.get("gpu"):
        check("static.gpu", static["gpu"], GPU_STATIC)
    check("static.limits", static.get("limits"), LIMITS)
    s = one_sample(base)
    s2 = one_sample(base)   # the first message may be the cached latest sample, without "row"
    s = s2 if "row" in s2 else s
    check("sample", s, SAMPLE)
    check("sample.cpu", s.get("cpu"), CPU)
    check("sample.mem", s.get("mem"), MEM)
    if s.get("gpu"):
        check("sample.gpu", s["gpu"], GPU)
    check("sample.game", s.get("game"), GAME)
    check("sample.self", s.get("self"), SELF)
    check("sample.alerts", s.get("alerts"), ALERTS)
    if "row" in s:
        check("sample.row", s["row"], ROW)
    hist = get(base, "/api/history")
    if not isinstance(hist, list):
        problems.append("history: expected a list")
    elif hist:
        check("history[0]", hist[0], ROW)
    check("phone", get(base, "/api/phone"), PHONE)
    asset(base, "/themes/lcars.webp", "image/webp")
    asset(base, "/fonts/rajdhani-600.woff2", "font/woff2")
    if static.get("has_cpu_power") and "power_w" not in s.get("cpu", {}):
        problems.append("sample.cpu.power_w: missing although has_cpu_power is true")
    if (static.get("gpu") or {}).get("has_hotspot") and not (static.get("limits") or {}).get("hotspot"):
        problems.append("static.limits.hotspot: missing although gpu.has_hotspot is true")

    gpu = static.get("gpu") or {}
    print(f"{base}: {static.get('platform', '?')} · {static.get('cpu_model')} · "
          f"{gpu.get('name', 'no GPU')} ({gpu.get('vendor', '-')})")
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("OK: every field the dashboard page needs is there.")


if __name__ == "__main__":
    main()
