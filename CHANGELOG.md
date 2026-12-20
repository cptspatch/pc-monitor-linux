# Changelog (Linux edition)

Linux is the main edition: the Windows edition copies the shared files (the page,
`alerts.py`, `limits.py`, `phone.py`) from a Linux release. When a release needs new
data from the Windows data service, it says so in a "Windows:" line.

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
