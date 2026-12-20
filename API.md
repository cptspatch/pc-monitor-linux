# The data service and the dashboard page

The dashboard page (`static/index.html`) is **shared by both editions**. It talks only to
the data service over HTTP, and everything that differs between PCs or operating systems
reaches it as data described here. The page never checks which operating system it's on.

- **Linux edition** (this repo): the data service is `server.py`.
- **Windows edition** (https://github.com/cptspatch/pc-monitor-windows): its own
  `server.py`, fed by LibreHardwareMonitor and PresentMon. Its build copies the shared
  files from a tagged Linux release (see "Keeping the editions in sync" below).

Check any running data service with:

    python3 tools/check_api.py http://localhost:8765

It fetches every endpoint, waits for one live sample, and lists missing or wrong fields.
It exits with status 1 if anything required is missing.

## Endpoints

| Path | What |
|---|---|
| `/` | the page |
| `/api/static` | facts that don't change while it runs (JSON object, below) |
| `/api/stream` | Server-Sent Events: one sample (JSON, below) per second, `: ping` every 15 s when idle |
| `/api/history` | the last hour of 1 s rows (JSON list); `?res=coarse` gives 24 h of 10 s rows |
| `/api/phone` | the Phone dialog's contents (below) |
| `/companion` | optional picture for the status panel (png/webp/jpg), 404 if none |
| `/themes/<file>` | a theme's art from `static/themes/` (png/webp/jpg/svg), 404 if missing |
| `/fonts/<file>` | a theme's font from `static/fonts/` (woff2) |

The service has no POST endpoints: phones on the Wi-Fi can look, never change anything.

## `/api/static`

Required unless marked optional. "null" means the value may be `null`.

| Field | Type | Meaning |
|---|---|---|
| `cpu_model` | string | e.g. "AMD Ryzen 7 7800X3D 8-Core Processor" |
| `cpu_temp_label` | string | which sensor "CPU temperature" is, shown in the chart legend: "Tctl", "Package" |
| `ram_total_gb` | number | |
| `started` | number | Unix time the service started |
| `interval` | number | seconds between samples (1) |
| `coarse_every` | number | fine samples per coarse row (10) |
| `gpu` | object | `{}` when no supported GPU. Fields below |
| `gpu.name` | string | e.g. "NVIDIA GeForce RTX 3080", "AMD Radeon RX 7800 XT" |
| `gpu.vendor` | string | "nvidia" or "amd" |
| `gpu.integrated` | bool | graphics built into the CPU |
| `gpu.vram_total_gb` | number | for built-in graphics: carve-out + shared RAM |
| `gpu.has_hotspot` | bool | reports a hot spot (junction) temperature: Radeon cards |
| `gpu.has_throttle` | bool | reports throttle reasons (`gpu.throttle` list): NVIDIA on Linux |
| `gpu.power_is_chip` | bool, optional | the power reading is the whole chip's (built-in graphics) |
| `limits` | object | alert temperatures for this PC's parts, `[warning, critical]` in °C. The page and `alerts.py` use the same ones |
| `limits.cpu_temp` | [n, n] | e.g. [80, 87] for a 7800X3D (TjMax 89) |
| `limits.gpu_temp` | [n, n] | NVIDIA [78, 83], Radeon edge [80, 88] |
| `limits.hotspot` | [n, n] or null | Radeon hot spot [100, 107] |
| `limits.hotspot_crit` | number or null | where the hot spot slows the card down (110) |
| `has_cpu_power` | bool | CPU package power is reported (`cpu.power_w`): Windows edition |
| `swap_label` | string, optional | "Swap/zram" (default) or "Page file" |
| `elevated` | bool, optional | Windows: running with admin rights. `false` shows a warning |
| `elevated_hint` | string, optional | the text of that warning |
| `platform` | string, optional | "linux" or "windows": for logs and people, not for the page |
| `version` | string, null, optional | the app's version, e.g. "1.2.0", shown as "v1.2.0" after the title. Read from the `VERSION` file; nothing is shown without it |

What the page does with them:
- 4th tile on the CPU side: `gpu.has_throttle` → "GPU clock limiters"; else `has_cpu_power`
  → "CPU power"; else `gpu.has_hotspot` → "GPU hot spot"; else "GPU clock".
- `gpu.has_hotspot`: hot spot line in the temperature chart (scale to 110 °C), hot spot
  row in the Alerts panel and the data table, hot spot in the GPU temperature tile.
- `gpu.has_throttle`: the "GPU throttled" strip in the clocks chart and the "Held back"
  column; `has_cpu_power`: CPU line in the power chart ("Power (W)") and a "CPU W" column.
- No `gpu.power_limit_w` in samples: power meters scale to the session's peak.

## A sample (`/api/stream`, also each row's source)

| Field | Type | Meaning |
|---|---|---|
| `t` | number | Unix time |
| `cpu.util`, `cpu.max_core` | number | % all threads, % busiest thread |
| `cpu.per_core` | [number] | % per thread |
| `cpu.freq` | [number] | MHz per thread (may be `[]`) |
| `cpu.temp` | number, null | the `cpu_temp_label` sensor, °C |
| `cpu.temps` | object | all CPU sensors by label: AMD `Tccd1`..., Intel `Core 0`... (shown in the tile) |
| `cpu.governor` | string, null | Linux CPU governor |
| `cpu.load1` | number, null | Linux load average (Windows: null) |
| `cpu.power_w` | number, null | CPU package power (when `has_cpu_power`) |
| `mem.used_gb`, `mem.percent`, `mem.swap_used_gb` | number | |
| `gpu` | object | `{}` when no GPU. Every field may be null |
| `gpu.util`, `gpu.mem_util` | number | %, memory controller % |
| `gpu.temp`, `gpu.hotspot` | number | °C (hot spot: Radeon) |
| `gpu.vram_used_gb` | number | |
| `gpu.clock_core`, `gpu.clock_mem` | number | MHz |
| `gpu.power_w`, `gpu.power_limit_w` | number | W |
| `gpu.fan` | number | % |
| `gpu.pstate` | number | NVIDIA P-state |
| `gpu.throttle` | [string], null | e.g. ["Power limit"]; null when not reported |
| `gpu.asleep` | bool | a laptop graphics card that's switched off |
| `game.active` | bool | a game is running and logging frames |
| `game.game`, `game.fps`, `game.low1_fps`, `game.low01_fps` | | when active |
| `game.last_game` | object, null | the last game's summary (`game`, ...) after it closed |
| `game.capture` | string, optional | "off": FPS capture isn't running (Windows, no admin) |
| `self.cpu`, `self.rss_mb` | number | the service's own CPU % (of one core) and memory |
| `alerts.active` | [{id, level, msg}] | current alerts, worst first |
| `alerts.log` | [{seq, t, id, name, level, msg}] | recent alerts; level "warning", "critical" or "cleared" |
| `alerts.seq` | number | id of the newest alert (the page sounds new ones only) |
| `row` | object | this sample as a history row (below) |

## History rows (`/api/history`, `row`)

`t`, `cpu_util`, `cpu_max_core`, `cpu_temp`, `cpu_freq_max`, `cpu_power` (optional),
`gpu_util`, `gpu_temp`, `gpu_hotspot`, `gpu_vram`, `gpu_power`, `gpu_clock`,
`gpu_throttle` (0/1), `ram_used`, `fps`, `ft_avg`, `ft_max`. Missing data: `null`.
Coarse rows average each field over 10 s, except temperatures, `cpu_max_core`,
`gpu_throttle` and `ft_max`, which keep the peak.

## `/api/phone`

`{"enabled": bool, "reason": "" | "off" | "local-server" | "no-network", "urls": [...],
"qr": "<svg…>" (optional), "how_to_enable": "<html>" (when off)}`. Made by the shared
`phone.py`, which knows each edition's on/off switch.

## Keeping the editions in sync

Linux is the main edition. The Windows edition is built to match it.

- **Shared files**, edited only in this repo: `static/index.html`, `static/companion.png`,
  `static/themes/`, `static/fonts/`, `alerts.py`, `limits.py`, `phone.py`. The Windows build copies them from a tagged Linux release
  (`LINUX_VER` in its `build.sh`) and keeps no copies of its own.
- **A new feature** is built and released here first. If it needs data the Windows
  service doesn't send yet, add it to this file and note "Windows: needs …" under the
  release in CHANGELOG.md. Then, in the Windows project: raise `LINUX_VER`, add the data,
  run `tools/check_api.py` against it, build and release. Its changelog says which Linux
  release it matches.
- Each edition keeps its own version number.
