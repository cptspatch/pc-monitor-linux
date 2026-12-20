# Changelog (Linux edition)

Linux is the main edition: the Windows edition copies the shared files (the page,
`alerts.py`, `limits.py`, `phone.py`) from a Linux release. When a release needs new
data from the Windows data service, it says so in a "Windows:" line.

## 1.2.0 (2026-12-20)

- **22 new themes** (24 in all), picked from the Theme list and remembered: Standard
  (Midnight, Daylight, Slate Mono, OLED Black, High Contrast), Popular palettes
  (Catppuccin Mocha, Tokyo Night, Nord, Gruvbox Dark, with their published colours),
  Franchise (LCARS, Mass Effect, WoW Quest Log, FFXIV Aether), Games (Counter-Strike,
  V Rising, Cyberpunk 2077, GTA 6 Vice City) and Crew (Crimson, Teal, Gold, Violet,
  Ice Blue). Each is a pure reskin: every panel stays exactly where it is, at any window
  size. Neon HUD and Hyperspace look as before.
- Each theme is one block of CSS variables plus one line in the page's `THEMES` list,
  with optional art in `static/themes/` (a theme without its art file still works).
  The franchise, game and crew themes come with their own art (WebP with transparency,
  at most 1696x724). The crew have two looks each: click her to switch; each theme
  remembers its choice. Their fonts (all SIL Open Font License) are in `static/fonts/`,
  so they look the same on every PC, offline too.
- ‹ › buttons beside the Theme list step to the previous or next theme; the list and its
  buttons stay in the same place in every theme, so you can click through quickly.
- **The version shows in the header** ("v1.2.0"), from the new `VERSION` file, which
  `build.sh` also reads (it replaces `APP_VER` there). `/api/static` has `version`.
- `tools/demo_server.py` (the page with fixed made-up data) and `tools/screenshots.py`
  (every theme, plus a check that no panel moved and no text overflows).
- Windows: copy `static/themes/` and `static/fonts/`; serve `/themes/<file>` and
  `/fonts/<file>` (see API.md); send `version` in `/api/static`.

## 1.1.0 (2026-12-20)

- **One dashboard page for both editions.** Everything that differs between PCs reaches
  the page as data (see API.md): CPU package power tile and chart line (`has_cpu_power`),
  "Page file" label, the admin warning, "FPS capture off", and the Phone dialog's "how to
  turn it on" text. The Windows edition can now use this page as it is.
- `limits.py`: alert temperatures for each CPU and GPU, shared with Windows.
- `phone.py` knows both editions' on/off switch (settings file, Windows registry).
- `tools/check_api.py` checks a running data service against API.md.
- Windows: send `has_cpu_power`, `swap_label`, `elevated_hint`, `cpu_temp_label`,
  `limits` (from `limits.py`), `gpu.vendor`/`integrated`/`has_hotspot`/`has_throttle`;
  build `Alerts(vram, limits)`.

## 1.0.0 (2026-12-20)

First release for other people's PCs.
- **Installer:** one `PC-Monitor-Linux-Setup.run` for any x86_64 distro (`./build.sh`).
  Installs for the current user, offers the window packages, phone viewing, start at
  login and MangoHud setup; upgrades in place; uninstall from the menu.
- **Phone viewing** over Wi-Fi with a QR code (ported from the Windows edition's 2.0).
- **AMD and NVIDIA in one app:** NVIDIA GeForce through NVML, AMD Radeon through the
  amdgpu driver (graphics cards and built-in Radeon graphics). Picks the graphics card
  on PCs with two GPUs. Radeon: hot spot tile, chart line and alert.
- **Intel CPUs:** CPU temperature from coretemp. Alert limits now follow each CPU's TjMax
  instead of the 7800X3D's fixed 80/87 °C.
- **Browser mode** when the system can't have the window packages.
- The data service keeps running if one sample fails (an unexpected sensor), instead
  of stopping.
