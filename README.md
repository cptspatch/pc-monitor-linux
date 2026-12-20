# PC Monitor: Linux edition

> Using Windows? Get **[PC Monitor for Windows](https://github.com/cptspatch/pc-monitor-windows)**.

## Download and install
1. Download **[PC-Monitor-Linux-Setup.run](https://github.com/cptspatch/pc-monitor-linux/releases/latest/download/PC-Monitor-Linux-Setup.run)**.
2. Open a terminal in the folder you saved it to (usually Downloads) and run:

       sh PC-Monitor-Linux-Setup.run

3. Answer the few questions (Enter picks the suggested answer), then open **PC Monitor**
   from your app menu.

Works on any 64-bit PC with Ubuntu, Linux Mint, Pop!_OS, Fedora, Nobara, Arch, CachyOS,
Garuda, Manjaro, Bazzite and similar. To update, run a newer installer the same way; to
uninstall, right-click PC Monitor in the menu. The user guide is in
[packaging/README.txt](packaging/README.txt).

## What it is
A lightweight dashboard for watching the PC while gaming: CPU/GPU usage, temps,
GPU power vs limit, clocks, GPU throttle reasons, VRAM, RAM, and per-thread CPU load,
with history (5 min / 15 min / 1 h at 1 s resolution, whole session at 10 s).

![PC Monitor in the LCARS theme](docs/screenshots/lcars.png)

## Themes
24 looks, picked from **Theme** at the top right and remembered. Every theme is a pure
reskin: the panels never move. The version you're running shows after the title.

![All 24 themes](docs/screenshots/all-themes.png)

| Midnight | Daylight | GTA 6 Vice City |
|---|---|---|
| ![Midnight](docs/screenshots/midnight.png) | ![Daylight](docs/screenshots/daylight.png) | ![Vice City](docs/screenshots/vicecity.png) |

- **Originals:** Neon HUD, Hyperspace
- **Standard:** Midnight, Daylight, Slate Mono, OLED Black, High Contrast
- **Popular palettes:** Catppuccin Mocha, Tokyo Night, Nord, Gruvbox Dark (their official colours,
  to match your editor and terminal)
- **Franchise:** LCARS, Mass Effect, WoW Quest Log, FFXIV Aether
- **Games:** Counter-Strike, V Rising, Cyberpunk 2077, GTA 6 Vice City
- **Crew:** Crimson, Teal, Gold, Violet, Ice Blue

Fan themes, not affiliated with or endorsed by the games' makers.

**Adding a theme** (in `static/index.html`): one `html[data-theme="id"]` block of CSS
variables (the list is at the top of the theme pack section), one line in `THEMES`, and
optionally a picture `static/themes/<id>.webp` (or `.png`/`.svg`; transparent, at most
1696x724; more looks as `<id>-2.webp`, `<id>-3.webp`…, which a click on the picture
cycles through; shown bottom right, scaled to fit, never cropped;
without it the theme still works). To check it: `.venv/bin/python tools/demo_server.py &`
then `python3 tools/screenshots.py /tmp/shots id --boxes`.

## Hardware it supports
- **NVIDIA GeForce** (proprietary driver, through NVML): everything, including the
  reasons the GPU is held back (power limit, thermal...).
- **AMD Radeon** (amdgpu driver, from sysfs): usage, edge and hot spot temperature, fan,
  power and power limit, clocks, VRAM. No throttle reasons (the driver has no simple
  ones), so the fourth tile shows the hot spot instead (alerts at 100/107 °C, it slows
  down at 110). Radeon graphics built into a Ryzen CPU (and the Steam Deck) also work:
  the power shown is the whole chip's, and "graphics memory" includes the shared RAM.
- With two GPUs it shows the graphics card, not the one built into the CPU (this PC: the
  RTX 3080, not the Ryzen's Radeon 610M). Override with `"gpu"` in settings.json:
  `"nvidia"`, `"amd"` or `"card0"`.
- **CPU temperature:** AMD Ryzen (k10temp or zenpower) and Intel (coretemp). Alert
  limits follow the CPU's TjMax: 9 and 2 °C below it (7800X3D: 89 → 80/87; Intel
  reports its own, usually 100 → 91/98). See `limits_for()` in server.py; the page gets
  the same limits from `/api/static`.
- Not supported: Intel GPUs, and NVIDIA on the open nouveau driver (no GPU data).
- Tested 2026-12-20 on real hardware (RTX 3080, Radeon 610M, 7800X3D), a simulated
  RX 7800 XT sysfs folder (`"gpu": "/path/to/device"` loads one), and a simulated Intel
  coretemp sensor. No real Radeon graphics card or Intel CPU yet.

## Running it from this folder (for development)

Start **PC Monitor** from the application menu (System section), or run `./pc-monitor`.
It opens in its own window, starts the data service, and stops it when the window closes.
Menu entry: `~/.local/share/applications/local.PCMonitor.desktop`.
If WebKitGTK isn't installed it opens in the web browser instead (`--browser` forces that).

## Installer (for other people's PCs)

    ./build.sh      # -> dist/PC-Monitor-Linux-Setup.run  (bump VERSION first)

One self-extracting file for any x86_64 distro. The user runs `sh PC-Monitor-Linux-Setup.run`
in a terminal (double-clicking it reopens itself in a terminal). It installs for that user
only, into `~/.local/share/pc-monitor`, with a menu entry; rerunning a newer one upgrades in
place and offers the last answers as defaults. It asks:
- to install the window packages if missing (pacman / apt / dnf / zypper; one sudo prompt).
  Read-only systems (Bazzite, SteamOS) get no packages; Bazzite already has them, others
  fall back to the browser.
- phone viewing (default yes; adds a home-network-only firewall rule if ufw/firewalld is on)
- start at login, minimized (default no)
- MangoHud FPS setup (installs MangoHud, adds `output_folder`/`autostart_log=1` to its config,
  keeps the rest, backs it up first)

The app's Python libraries (psutil, nvidia-ml-py, segno) are bundled in `lib/`, so the
system's own Python runs it: no venv, pip or internet needed. Uninstall: right-click the
menu entry, or `~/.local/share/pc-monitor/uninstall.sh`.
Tested 2026-12-20 in containers: Ubuntu 22.04 and 24.04, Fedora 45, Arch, and a
read-only Fedora (browser mode); on this PC in a scratch home folder (window mode).
Bazzite checked from its image contents only.

## Viewing it on your phone or tablet
Handy when you have no second screen: put your phone next to the keyboard while you play.
1. Open PC Monitor on the PC and click the **📱 Phone** button at the top right.
2. Point your phone's camera at the QR code and tap the link that appears.
   (Or type the address shown under the code into your phone's browser.)
3. Optional: in your phone's browser, "Add to Home Screen" for one-tap access next time.

Good to know:
- The phone must be on the same Wi-Fi as the PC (not on mobile data). A guest Wi-Fi
  network is usually kept separate from the home network, so it won't work from there.
- PC Monitor must be open on the PC. Closing its window stops the phone view too.
- The address can change after your router restarts. If the phone page stops loading,
  click **Phone** on the PC again and rescan.
- Anyone on your home Wi-Fi could open the page too. It is read-only: nothing on the
  page can change anything on the PC.

Phone viewing is on by default. To turn it off, create `~/.config/pc-monitor/settings.json`
with `{"phone_access": false}` and reopen PC Monitor. If a firewall is turned on (firewalld
isn't running on this PC now), allow port 8765/tcp from the local network only.

Without a window:

    ./run.sh                  # http://localhost:8765 (this PC only)
    ./run.sh --host 0.0.0.0   # also reachable from your phone on the same Wi-Fi

## How it stays light
- Samples once per second; runs at reduced priority (`nice 10`).
- GPU data comes from NVML directly (no `nvidia-smi` subprocesses).
- Page draws on canvas only when new data arrives, and not at all while the tab is hidden.
- Header shows the backend's own CPU and RAM use.

## Files
- `server.py`: sampler + HTTP server (stdlib, psutil), CPU temps
- `gpus.py`: GPU readers (NVIDIA via nvidia-ml-py, AMD via amdgpu sysfs) and the choice
- `static/index.html`: the dashboard page (no external libraries)
- `app.py`: starts the data service and opens the window or browser; `window.py`: the
  GTK + WebKit window; `pc-monitor`: launcher for this folder (uses `.venv`)
- `settings.py`: `~/.config/pc-monitor/settings.json` (`phone_access`, `mango_dir`)
- `build.sh`, `packaging/`: the installer (`install.sh`, `uninstall.sh`, the installed
  launcher, `README.txt` for users, the icon)
- `mango.py`: MangoHud log reader
- `phone.py`: phone viewing (home-network address, QR code, on/off setting)
- `limits.py`: alert temperatures for each CPU and GPU
- `API.md`: the data the page reads; `tools/check_api.py` checks a running data service

The page, `alerts.py`, `limits.py` and `phone.py` are shared with the
[Windows edition](https://github.com/cptspatch/pc-monitor-windows), which copies them
from a release of this repo: change them here (see API.md).

## Not included (yet)
- CPU package power (RAPL counter is root-only; deliberately left locked)
- Motherboard fan speeds (the `asus` hwmon driver exposes none on this board)


## Game FPS and frametimes (MangoHud)
The dashboard reads MangoHud's per-frame CSV logs from `~/.local/share/mangohud-logs`
(change with `--mango-dir`). Logs older than 2 days in that folder are deleted
automatically (`--keep-days 0` to keep them). MangoHud needs, in `~/.config/MangoHud/MangoHud.conf`:

    output_folder=/home/YOU/.local/share/mangohud-logs
    autostart_log=1
    # no log_interval / log_duration: log every frame, for the whole game

and the game launched with `mangohud %command%` (Steam launch options).
The overlay must be enabled: `no_display` turns logging off.

## Themes and status-panel image
Pick a theme from the **Theme** dropdown in the header; it switches instantly and is remembered.
- **Neon HUD**: cyan/pink telemetry overlay (GPU = cyan, CPU = pink).
- **Hyperspace**: original space-opera look: starfield, cockpit targeting-computer gauge,
  angled instrument panels, monospace readouts, and two original droids in a hangar bay
  whose eyes glow blue when all is well and turn amber or red during an alert
  (GPU = hologram blue, CPU = amber, busiest thread = green). No franchise logos or assets.

Themes are CSS variables plus `html[data-theme="…"]` rules in `static/index.html`;
add one by copying the Hyperspace block and adding it to `THEME_TITLES` and the dropdown.
The picture in the bottom-right panel is `static/companion.png`, cut out of the
Gemini mockup image. Replace it with any transparent PNG (or `.webp` / `.jpg`); delete it
to show just the status bubble.

## Alerts
Checked by the backend every second (`alerts.py`), so they work while the window is minimized.
A condition must last 5 s to alert, and must drop 2 units below its threshold for 10 s to clear.

| Alert | Warning | Critical |
|---|---|---|
| GPU temperature | 78 °C | 83 °C |
| CPU temperature (Tctl) | 80 °C | 87 °C |
| GPU thermal throttling | | any |
| VRAM | 95% | |
| RAM | 92% | |

New alerts flash a banner under the header and play a short tone. The Alerts panel picks
the sound mode (critical only / all / off, remembered) and has a Test alert button.

## Start at login
`~/.config/autostart/local.PCMonitor.desktop` opens PC Monitor at login (toggle it in
System Settings → Autostart). Add `--minimized` to its `Exec=` line to start it in the taskbar.
